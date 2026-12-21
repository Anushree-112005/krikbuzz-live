"""PredictX Arena: next-over prediction locking, scoring, and leaderboard."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.delivery import Delivery
from app.models.match import Innings, Match, MatchStatus
from app.models.prediction import (
    Prediction,
    PredictionBucket,
    PredictionStatus,
    UserScore,
)
from app.models.user import User
from app.services.matchpulse import bucket_for_over_runs

BUCKET_ORDER: tuple[str, ...] = ("0-5", "6-10", "11+")
EXACT_POINTS = 10
ADJACENT_POINTS = 3
MISS_POINTS = 0


class DuplicatePredictionError(Exception):
    """Raised when a fan submits more than one prediction for the same innings & over."""


class PredictionLockedError(Exception):
    """Raised when a prediction targets an over that has already started or completed."""


def score_prediction_bucket(predicted_bucket: str, actual_runs: int) -> tuple[str, int, bool]:
    """Return (actual_bucket, points_awarded, is_exact_correct)."""
    actual_bucket = bucket_for_over_runs(actual_runs)
    pred_idx = BUCKET_ORDER.index(predicted_bucket)
    actual_idx = BUCKET_ORDER.index(actual_bucket)
    distance = abs(pred_idx - actual_idx)
    if distance == 0:
        return (actual_bucket, EXACT_POINTS, True)
    if distance == 1:
        return (actual_bucket, ADJACENT_POINTS, False)
    return (actual_bucket, MISS_POINTS, False)


def serialize_prediction(pred: Prediction) -> dict[str, Any]:
    return {
        "id": pred.id,
        "match_id": pred.match_id,
        "user_id": pred.user_id,
        "innings": pred.innings,
        "over": pred.over,
        "bucket": pred.bucket.value,
        "actual_runs": pred.actual_runs,
        "is_correct": pred.is_correct,
        "points_awarded": pred.points_awarded,
        "status": pred.status.value,
        "created_at": pred.created_at.isoformat() if pred.created_at else None,
        "scored_at": pred.scored_at.isoformat() if pred.scored_at else None,
    }


async def submit_prediction(
    session: AsyncSession,
    *,
    match_id: str,
    user_id: str,
    innings: int,
    over: int,
    bucket: PredictionBucket,
) -> Prediction:
    match = await session.get(Match, match_id)
    if match is None:
        raise LookupError(f"Match '{match_id}' not found.")

    if match.status == MatchStatus.COMPLETED:
        raise PredictionLockedError("Match is already completed; predictions are closed.")

    if innings not in (1, 2):
        raise ValueError("innings must be 1 or 2.")
    if over < 1 or over > match.overs_limit:
        raise ValueError(f"over must be between 1 and {match.overs_limit}.")

    if innings < match.current_innings:
        raise PredictionLockedError(f"Innings {innings} has already ended; over {over} is locked.")

    # Check if the target over has already started (including illegal deliveries like wides).
    if innings == match.current_innings:
        inn_res = await session.execute(
            select(Innings).where(
                Innings.match_id == match_id,
                Innings.innings_number == innings,
            )
        )
        inn = inn_res.scalar_one_or_none()
        if inn is not None:
            if inn.is_completed:
                raise PredictionLockedError(f"Innings {innings} is completed; predictions are locked.")
            target_over_zero = over - 1
            if inn.legal_balls >= (target_over_zero * 6) + 1:
                raise PredictionLockedError(
                    f"Over {over} of innings {innings} has already started and is locked."
                )
            started_ball = await session.scalar(
                select(Delivery.id)
                .where(
                    Delivery.innings_id == inn.id,
                    Delivery.over_number == target_over_zero,
                )
                .limit(1)
            )
            if started_ball is not None:
                raise PredictionLockedError(
                    f"Over {over} of innings {innings} has already started and is locked."
                )

    existing = await session.scalar(
        select(Prediction.id).where(
            Prediction.match_id == match_id,
            Prediction.user_id == user_id,
            Prediction.innings == innings,
            Prediction.over == over,
        )
    )
    if existing is not None:
        raise DuplicatePredictionError(
            f"You have already submitted a prediction for innings {innings}, over {over}."
        )

    prediction = Prediction(
        match_id=match_id,
        user_id=user_id,
        innings=innings,
        over=over,
        bucket=bucket,
        status=PredictionStatus.PENDING,
    )
    session.add(prediction)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise DuplicatePredictionError(
            f"You have already submitted a prediction for innings {innings}, over {over}."
        ) from None
    await session.refresh(prediction)
    return prediction


async def score_completed_over(
    session: AsyncSession,
    *,
    match_id: str,
    innings: int,
    over: int,
    actual_runs: int,
    commit: bool = True,
) -> list[dict[str, Any]]:
    """Idempotently score all pending predictions for a completed over."""
    res = await session.execute(
        select(Prediction)
        .where(
            Prediction.match_id == match_id,
            Prediction.innings == innings,
            Prediction.over == over,
            Prediction.status == PredictionStatus.PENDING,
        )
        .with_for_update()
    )
    pending = list(res.scalars().all())
    if not pending:
        return []

    now = datetime.now(timezone.utc)
    scored_summaries: list[dict[str, Any]] = []

    for pred in pending:
        actual_bucket, points, is_correct = score_prediction_bucket(
            pred.bucket.value, actual_runs
        )
        pred.actual_runs = actual_runs
        pred.is_correct = is_correct
        pred.points_awarded = points
        pred.status = PredictionStatus.SCORED
        pred.scored_at = now

        score_res = await session.execute(
            select(UserScore)
            .where(UserScore.match_id == match_id, UserScore.user_id == pred.user_id)
            .with_for_update()
        )
        user_score = score_res.scalar_one_or_none()
        if user_score is None:
            user_score = UserScore(
                match_id=match_id,
                user_id=pred.user_id,
                total_points=0,
                correct_predictions=0,
                total_predictions=0,
                current_streak=0,
            )
            session.add(user_score)

        user_score.total_points += points
        user_score.total_predictions += 1
        if is_correct:
            user_score.correct_predictions += 1
            user_score.current_streak += 1
        else:
            user_score.current_streak = 0

        scored_summaries.append(
            {
                "prediction_id": pred.id,
                "user_id": pred.user_id,
                "innings": innings,
                "over": over,
                "predicted_bucket": pred.bucket.value,
                "actual_runs": actual_runs,
                "actual_bucket": actual_bucket,
                "is_correct": is_correct,
                "points_awarded": points,
            }
        )

    if commit:
        await session.commit()
    else:
        await session.flush()

    return scored_summaries


async def get_leaderboard(session: AsyncSession, match_id: str) -> dict[str, Any]:
    match = await session.get(Match, match_id)
    if match is None:
        raise LookupError(f"Match '{match_id}' not found.")

    res = await session.execute(
        select(UserScore, User.name)
        .join(User, User.id == UserScore.user_id)
        .where(UserScore.match_id == match_id)
    )
    rows = res.all()

    entries: list[dict[str, Any]] = []
    for score, user_name in rows:
        accuracy = (
            round((score.correct_predictions / score.total_predictions) * 100.0, 1)
            if score.total_predictions > 0
            else 0.0
        )
        entries.append(
            {
                "user_id": score.user_id,
                "name": user_name,
                "total_points": score.total_points,
                "correct_predictions": score.correct_predictions,
                "total_predictions": score.total_predictions,
                "accuracy": accuracy,
                "current_streak": score.current_streak,
            }
        )

    # Rank by total points, accuracy, streak, correct count, then name.
    entries.sort(
        key=lambda e: (
            -e["total_points"],
            -e["accuracy"],
            -e["current_streak"],
            -e["correct_predictions"],
            e["name"].lower(),
        )
    )
    for rank, item in enumerate(entries, start=1):
        item["rank"] = rank

    return {
        "match_id": match_id,
        "scoring_rules": {
            "exact": EXACT_POINTS,
            "adjacent": ADJACENT_POINTS,
            "miss": MISS_POINTS,
        },
        "leaderboard": entries,
    }


async def get_user_predictions(
    session: AsyncSession, match_id: str, user_id: str
) -> list[dict[str, Any]]:
    res = await session.execute(
        select(Prediction)
        .where(Prediction.match_id == match_id, Prediction.user_id == user_id)
        .order_by(Prediction.innings.asc(), Prediction.over.asc())
    )
    return [serialize_prediction(p) for p in res.scalars().all()]

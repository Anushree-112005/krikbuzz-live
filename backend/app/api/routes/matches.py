"""Match query APIs and admin-only simulation endpoint."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.delivery import Delivery, ExtraType
from app.models.match import Innings, Match, Player
from app.models.user import User
from app.schemas.matches import (
    BallsListResponse,
    MatchesListResponse,
    MatchSummaryOut,
    MatchSummaryScore,
    SimulateRequest,
)
from app.services.scoring_engine import (
    DeliveryInput,
    compute_required_run_rate,
    compute_run_rate,
    derive_innings_state,
    format_overs,
)
from app.services.scoring_service import (
    _batting_order,
    _select_bowler_pool,
    get_match_analytics,
)
from app.services.simulator import demo_simulator

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("", response_model=MatchesListResponse)
async def list_matches(db: AsyncSession = Depends(get_db)) -> MatchesListResponse:
    matches = list(
        (await db.execute(select(Match).order_by(Match.is_demo.desc(), Match.created_at.desc())))
        .scalars()
        .all()
    )
    items: list[MatchSummaryOut] = []

    for match in matches:
        inn_res = await db.execute(
            select(Innings).where(
                Innings.match_id == match.id,
                Innings.innings_number == match.current_innings,
            )
        )
        innings = inn_res.scalar_one_or_none()
        score: MatchSummaryScore | None = None

        if innings is not None:
            recent_deliveries = list(
                (
                    await db.execute(
                        select(Delivery)
                        .where(Delivery.innings_id == innings.id)
                        .order_by(Delivery.seq.desc())
                        .limit(12)
                    )
                )
                .scalars()
                .all()
            )
            recent_deliveries.reverse()
            recent_badges: list[str] = []
            for d in recent_deliveries:
                if d.is_wicket:
                    recent_badges.append("W")
                elif d.extra_type == ExtraType.WIDE:
                    recent_badges.append(f"{d.extra_runs}Wd" if d.extra_runs > 1 else "Wd")
                elif d.extra_type == ExtraType.NOBALL:
                    recent_badges.append(f"{d.runs_off_bat + d.extra_runs}Nb")
                elif d.extra_type == ExtraType.BYE:
                    recent_badges.append(f"{d.extra_runs}B")
                elif d.extra_type == ExtraType.LEGBYE:
                    recent_badges.append(f"{d.extra_runs}Lb")
                else:
                    recent_badges.append(str(d.runs_off_bat))

            rrr = (
                compute_required_run_rate(
                    match.target, innings.runs, innings.legal_balls, match.overs_limit
                )
                if innings.innings_number == 2
                else None
            )
            score = MatchSummaryScore(
                batting_team=innings.batting_team,
                bowling_team=innings.bowling_team,
                runs=innings.runs,
                wickets=innings.wickets,
                legal_balls=innings.legal_balls,
                overs=format_overs(innings.legal_balls),
                crr=compute_run_rate(innings.runs, innings.legal_balls),
                rrr=rrr,
                recent_balls=recent_badges,
            )

        items.append(
            MatchSummaryOut(
                id=match.id,
                title=match.title,
                team_a_name=match.team_a_name,
                team_a_short=match.team_a_short,
                team_b_name=match.team_b_name,
                team_b_short=match.team_b_short,
                venue=match.venue,
                overs_limit=match.overs_limit,
                status=match.status.value,
                current_innings=match.current_innings,
                target=match.target,
                result_text=match.result_text,
                is_demo=match.is_demo,
                latest_seq=match.latest_seq,
                score=score,
            )
        )

    return MatchesListResponse(matches=items)


@router.get("/{match_id}/balls", response_model=BallsListResponse)
async def get_match_balls(
    match_id: str,
    since: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> BallsListResponse:
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match '{match_id}' not found",
        )

    players = list(
        (await db.execute(select(Player).where(Player.match_id == match_id))).scalars().all()
    )
    player_names = {p.id: p.name for p in players}

    deliveries = list(
        (
            await db.execute(
                select(Delivery)
                .where(Delivery.match_id == match_id, Delivery.seq > since)
                .order_by(Delivery.seq.asc())
            )
        )
        .scalars()
        .all()
    )

    balls: list[dict[str, Any]] = []
    for d in deliveries:
        balls.append(
            {
                "type": "ball",
                "seq": d.seq,
                "matchId": d.match_id,
                "innings": d.innings_number,
                "over": d.over_number + 1,
                "over_number": d.over_number,
                "ball_in_over": d.ball_in_over,
                "over_label": f"{d.over_number}.{d.ball_in_over}",
                "batter_id": d.batter_id,
                "batter_name": player_names.get(d.batter_id, "Batter"),
                "non_striker_id": d.non_striker_id,
                "non_striker_name": player_names.get(d.non_striker_id, "Non-striker"),
                "bowler_id": d.bowler_id,
                "bowler_name": player_names.get(d.bowler_id, "Bowler"),
                "runs_off_bat": d.runs_off_bat,
                "extra_type": d.extra_type.value,
                "extra_runs": d.extra_runs,
                "total_runs": d.total_runs,
                "is_legal": d.is_legal,
                "is_wicket": d.is_wicket,
                "dismissal_type": d.dismissal_type,
                "dismissed_player_id": d.dismissed_player_id,
                "dismissed_player_name": (
                    player_names.get(d.dismissed_player_id)
                    if d.dismissed_player_id
                    else None
                ),
                "commentary": d.commentary,
                "commentary_source": d.commentary_source,
                "momentum_delta": d.momentum_delta,
                "momentum_score": d.momentum_score,
                "win_prob_batting": d.win_prob_batting,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
        )

    return BallsListResponse(balls=balls)


@router.get("/{match_id}/analytics")
async def get_analytics(
    match_id: str,
    innings: int | None = Query(default=None, ge=1, le=2),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    try:
        return await get_match_analytics(db, match_id, innings_number=innings)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from None


@router.post("/{match_id}/simulate")
async def simulate_match(
    match_id: str,
    payload: SimulateRequest | None = None,
    _admin: User = Depends(require_admin),
) -> dict[str, Any]:
    req = payload or SimulateRequest()
    has_override = any(
        (
            req.runs_off_bat is not None,
            req.extra_type is not None,
            req.extra_runs is not None,
            req.is_wicket,
            req.dismissal_type is not None,
            req.commentary is not None,
        )
    )

    delivery_override: DeliveryInput | None = None
    if has_override:
        if req.count > 1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="count must be 1 when specifying explicit delivery fields.",
            )
        extra_type = req.extra_type or ExtraType.NONE
        extra_runs = req.extra_runs if req.extra_runs is not None else (
            1 if extra_type != ExtraType.NONE else 0
        )
        delivery_override = DeliveryInput(
            runs_off_bat=req.runs_off_bat or 0,
            extra_type=extra_type,
            extra_runs=extra_runs,
            is_wicket=req.is_wicket,
            dismissal_type=req.dismissal_type,
            dismissed_is_non_striker=req.dismissed_is_non_striker,
            commentary=(req.commentary or "").strip(),
            commentary_source="admin" if req.commentary else "fallback",
        )

    all_events: list[dict[str, Any]] = []
    last_result = None
    try:
        for _ in range(req.count):
            last_result = await demo_simulator.simulate_one_step(
                match_id,
                delivery_input=delivery_override,
                bowler_id=req.bowler_id,
                broadcast=True,
            )
            all_events.extend(last_result.events)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from None
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from None

    return {
        "matchId": match_id,
        "action": last_result.action if last_result else "none",
        "status": last_result.match_status if last_result else "unknown",
        "latest_seq": last_result.seq if last_result else 0,
        "events": all_events,
    }

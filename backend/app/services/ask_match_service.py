"""Grounded Ask-the-Match service backed by PostgreSQL records and ai_qa_logs."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_log import AiQaLog
from app.models.delivery import Delivery
from app.models.match import Match, Player
from app.services.ai_service import UnifiedAIService, ai_service
from app.services.scoring_service import get_match_analytics


async def build_grounded_match_facts(session: AsyncSession, match_id: str) -> dict[str, Any]:
    """Assemble compact, factual match context directly from PostgreSQL."""
    match = await session.get(Match, match_id)
    if match is None:
        raise LookupError(f"Match '{match_id}' not found.")

    analytics = await get_match_analytics(session, match_id)
    players = list(
        (await session.execute(select(Player).where(Player.match_id == match_id))).scalars().all()
    )
    player_names = {p.id: p.name for p in players}

    recent_deliveries = list(
        (
            await session.execute(
                select(Delivery)
                .where(Delivery.match_id == match_id)
                .order_by(Delivery.seq.desc())
                .limit(6)
            )
        )
        .scalars()
        .all()
    )
    recent_deliveries.reverse()

    recent_log = [
        {
            "seq": d.seq,
            "over_label": f"{d.over_number}.{d.ball_in_over}",
            "batter": player_names.get(d.batter_id, "Batter"),
            "bowler": player_names.get(d.bowler_id, "Bowler"),
            "runs": d.total_runs,
            "extra_type": d.extra_type.value,
            "is_wicket": d.is_wicket,
            "commentary": d.commentary,
        }
        for d in recent_deliveries
    ]

    return {
        "match_id": match.id,
        "title": match.title,
        "venue": match.venue,
        "overs_limit": match.overs_limit,
        "toss_winner": match.toss_winner,
        "toss_decision": match.toss_decision,
        "status": analytics["status"],
        "innings": analytics["innings"],
        "batting_team": analytics["batting_team"],
        "bowling_team": analytics["bowling_team"],
        "runs": analytics["runs"],
        "wickets": analytics["wickets"],
        "overs": analytics["overs"],
        "crr": analytics["crr"],
        "rrr": analytics["rrr"],
        "target": analytics["target"],
        "result_text": analytics["result_text"],
        "extras": analytics["extras"],
        "recent_balls": analytics["recent_balls"],
        "total_deliveries_recorded": analytics["total_deliveries_recorded"],
        "batting_card": analytics["batting_card"][:6],
        "bowling_card": analytics["bowling_card"][:6],
        "fall_of_wickets": analytics["fall_of_wickets"],
        "matchpulse": {
            "is_official_stat": False,
            "current_momentum": analytics["matchpulse"]["current_momentum"],
            "momentum_label": analytics["matchpulse"]["momentum_label"],
            "win_prob_batting": analytics["matchpulse"]["win_prob_batting"],
            "win_prob_bowling": analytics["matchpulse"]["win_prob_bowling"],
            "turning_points": analytics["matchpulse"]["turning_points"][:3],
        },
        "recent_deliveries": recent_log,
    }


async def ask_the_match(
    session: AsyncSession,
    *,
    match_id: str,
    question: str,
    user_id: str | None = None,
    service: UnifiedAIService | None = None,
) -> dict[str, Any]:
    cleaned_question = question.strip()
    grounded_facts = await build_grounded_match_facts(session, match_id)

    active_ai = service or ai_service
    answer, provider, used_fallback = await active_ai.answer_match_question(
        cleaned_question, grounded_facts
    )

    log_entry = AiQaLog(
        match_id=match_id,
        user_id=user_id,
        question=cleaned_question,
        answer=answer,
        grounded_facts=grounded_facts,
        provider=provider,
    )
    session.add(log_entry)
    await session.commit()

    return {
        "answer": answer,
        "grounded_facts": grounded_facts,
        "provider": provider,
        "used_fallback": used_fallback,
    }

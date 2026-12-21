"""Transactional PostgreSQL persistence layer for cricket scoring & MatchPulse."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.delivery import Delivery, ExtraType, MatchEvent
from app.models.match import Innings, Match, MatchStatus, Player, PlayerRole
from app.services.matchpulse import (
    MatchPulsePoint,
    build_matchpulse_analytics,
    compute_delivery_pulse,
)
from app.services.scoring_engine import (
    DeliveryInput,
    InningsState,
    derive_innings_state,
    format_overs,
    normalize_and_validate_delivery,
)


@dataclass(frozen=True)
class RecordedDeliveryResult:
    delivery: Delivery
    state: InningsState
    pulse: MatchPulsePoint
    match_status: MatchStatus
    result_text: str | None
    event_payload: dict[str, Any]
    over_completed: bool
    completed_over: int | None
    completed_over_runs: int | None


def _select_bowler_pool(players: list[Player], bowling_team: str) -> list[str]:
    team_players = [p for p in players if p.team_name == bowling_team]
    bowlers = [
        p for p in team_players if p.role in (PlayerRole.BOWLER, PlayerRole.ALLROUNDER)
    ]
    # Prefer specialist bowlers first, ordered from lower batting order upward.
    bowlers.sort(
        key=lambda p: (0 if p.role == PlayerRole.BOWLER else 1, -p.batting_order)
    )
    pool = [p.id for p in bowlers]
    if not pool:
        pool = [p.id for p in sorted(team_players, key=lambda p: -p.batting_order)]
    return pool


def _batting_order(players: list[Player], batting_team: str) -> list[str]:
    team_players = sorted(
        (p for p in players if p.team_name == batting_team),
        key=lambda p: p.batting_order,
    )
    return [p.id for p in team_players]


def serialize_ball_event(
    *,
    delivery: Delivery,
    innings: Innings,
    match: Match,
    state: InningsState,
    pulse: MatchPulsePoint,
    player_names: dict[str, str],
) -> dict[str, Any]:
    """Serialize a ball event matching the required WebSocket contract."""
    over_label = f"{delivery.over_number}.{delivery.ball_in_over}"
    return {
        "type": "ball",
        "seq": delivery.seq,
        "matchId": match.id,
        "innings": delivery.innings_number,
        "over": delivery.over_number + 1,
        "over_number": delivery.over_number,
        "ball_in_over": delivery.ball_in_over,
        "over_label": over_label,
        "batter_id": delivery.batter_id,
        "batter_name": player_names.get(delivery.batter_id, "Batter"),
        "non_striker_id": delivery.non_striker_id,
        "non_striker_name": player_names.get(delivery.non_striker_id, "Non-striker"),
        "bowler_id": delivery.bowler_id,
        "bowler_name": player_names.get(delivery.bowler_id, "Bowler"),
        "runs_off_bat": delivery.runs_off_bat,
        "extra_type": delivery.extra_type.value,
        "extra_runs": delivery.extra_runs,
        "total_runs": delivery.total_runs,
        "is_legal": delivery.is_legal,
        "is_wicket": delivery.is_wicket,
        "dismissal_type": delivery.dismissal_type,
        "dismissed_player_id": delivery.dismissed_player_id,
        "dismissed_player_name": (
            player_names.get(delivery.dismissed_player_id)
            if delivery.dismissed_player_id
            else None
        ),
        "commentary": delivery.commentary,
        "commentary_source": delivery.commentary_source,
        "momentum_delta": delivery.momentum_delta,
        "momentum_score": delivery.momentum_score,
        "win_prob_batting": delivery.win_prob_batting,
        "is_turning_point": pulse.is_turning_point,
        "pulse_explanation": pulse.explanation,
        "score": {
            "batting_team": innings.batting_team,
            "bowling_team": innings.bowling_team,
            "runs": state.runs,
            "wickets": state.wickets,
            "legal_balls": state.legal_balls,
            "overs": state.overs,
            "extras": state.extras_total,
            "crr": state.crr,
            "rrr": state.rrr,
            "target": match.target,
            "status": match.status.value,
            "result_text": match.result_text,
            "recent_balls": state.recent_balls,
        },
        "created_at": delivery.created_at.isoformat() if delivery.created_at else None,
    }


def _count_consecutive_dots(deliveries: list[Delivery]) -> int:
    count = 0
    for d in reversed(deliveries):
        if d.is_legal and d.total_runs == 0 and not d.is_wicket:
            count += 1
        elif d.is_legal:
            break
    return count


async def record_delivery(
    session: AsyncSession,
    match_id: str,
    delivery_input: DeliveryInput,
    *,
    bowler_id: str | None = None,
    commit: bool = True,
) -> RecordedDeliveryResult:
    """Persist a validated cricket delivery with atomic monotonic seq & MatchPulse."""
    norm = normalize_and_validate_delivery(delivery_input)

    # Lock match row so concurrent simulator/admin calls strictly serialize seq allocation.
    match_res = await session.execute(
        select(Match).where(Match.id == match_id).with_for_update()
    )
    match = match_res.scalar_one_or_none()
    if match is None:
        raise LookupError(f"Match '{match_id}' not found.")
    if match.status == MatchStatus.COMPLETED:
        raise ValueError("Match is already completed.")
    if match.status == MatchStatus.INNINGS_BREAK:
        raise ValueError("Match is in innings break; start second innings before scoring.")

    innings_res = await session.execute(
        select(Innings).where(
            Innings.match_id == match_id,
            Innings.innings_number == match.current_innings,
        )
    )
    innings = innings_res.scalar_one_or_none()
    if innings is None:
        raise LookupError(
            f"Innings {match.current_innings} not found for match '{match_id}'."
        )
    if innings.is_completed:
        raise ValueError(f"Innings {innings.innings_number} is already completed.")

    players_res = await session.execute(
        select(Player).where(Player.match_id == match_id)
    )
    players = list(players_res.scalars().all())
    player_names = {p.id: p.name for p in players}

    batting_ids = _batting_order(players, innings.batting_team)
    bowler_pool = _select_bowler_pool(players, innings.bowling_team)

    existing_res = await session.execute(
        select(Delivery)
        .where(Delivery.innings_id == innings.id)
        .order_by(Delivery.seq.asc())
    )
    existing_deliveries = list(existing_res.scalars().all())

    state_before = derive_innings_state(
        deliveries=existing_deliveries,
        batting_order_ids=batting_ids,
        bowler_pool_ids=bowler_pool,
        overs_limit=match.overs_limit,
        target=match.target if innings.innings_number == 2 else None,
    )
    if state_before.is_completed:
        raise ValueError(f"Innings {innings.innings_number} is already completed.")
    if state_before.striker_id is None or state_before.non_striker_id is None:
        raise ValueError("Insufficient batters available to record delivery.")

    active_bowler_id = bowler_id or state_before.current_bowler_id
    if active_bowler_id is None or active_bowler_id not in player_names:
        raise ValueError("Invalid bowler_id for this match.")
    if not any(p.id == active_bowler_id and p.team_name == innings.bowling_team for p in players):
        raise ValueError("Bowler does not belong to the bowling team.")

    dismissed_player_id: str | None = None
    if norm.is_wicket:
        dismissed_player_id = (
            state_before.non_striker_id
            if norm.dismissed_is_non_striker
            else state_before.striker_id
        )

    over_number = state_before.next_over_number
    ball_in_over = state_before.next_ball_in_over

    # Compute MatchPulse point using actual prior state + this delivery.
    prev_momentum = existing_deliveries[-1].momentum_score if existing_deliveries else 0.0
    consecutive_dots = _count_consecutive_dots(existing_deliveries)
    runs_after = state_before.runs + norm.total_runs
    wickets_after = state_before.wickets + (1 if norm.is_wicket else 0)
    legal_balls_after = state_before.legal_balls + (1 if norm.is_legal else 0)

    pulse = compute_delivery_pulse(
        prev_momentum=prev_momentum,
        consecutive_dots_before=consecutive_dots,
        innings_number=innings.innings_number,
        over_number=over_number,
        overs_limit=match.overs_limit,
        target=match.target if innings.innings_number == 2 else None,
        runs_after=runs_after,
        wickets_after=wickets_after,
        legal_balls_after=legal_balls_after,
        runs_off_bat=norm.runs_off_bat,
        extra_type=norm.extra_type,
        total_runs=norm.total_runs,
        is_legal=norm.is_legal,
        is_wicket=norm.is_wicket,
        dismissal_type=norm.dismissal_type,
        max_wickets=state_before.max_wickets,
    )

    # Atomic strictly increasing sequence number per match.
    match.latest_seq += 1
    next_seq = match.latest_seq

    delivery = Delivery(
        match_id=match.id,
        innings_id=innings.id,
        seq=next_seq,
        innings_number=innings.innings_number,
        over_number=over_number,
        ball_in_over=ball_in_over,
        batter_id=state_before.striker_id,
        non_striker_id=state_before.non_striker_id,
        bowler_id=active_bowler_id,
        runs_off_bat=norm.runs_off_bat,
        extra_type=norm.extra_type,
        extra_runs=norm.extra_runs,
        total_runs=norm.total_runs,
        is_legal=norm.is_legal,
        is_wicket=norm.is_wicket,
        dismissal_type=norm.dismissal_type,
        dismissed_player_id=dismissed_player_id,
        commentary=norm.commentary,
        commentary_source=norm.commentary_source,
        momentum_delta=pulse.momentum_delta,
        momentum_score=pulse.momentum_score,
        win_prob_batting=pulse.win_prob_batting,
    )
    session.add(delivery)

    all_deliveries = [*existing_deliveries, delivery]
    state_after = derive_innings_state(
        deliveries=all_deliveries,
        batting_order_ids=batting_ids,
        bowler_pool_ids=bowler_pool,
        overs_limit=match.overs_limit,
        target=match.target if innings.innings_number == 2 else None,
    )

    # Persist derived innings totals.
    innings.runs = state_after.runs
    innings.wickets = state_after.wickets
    innings.legal_balls = state_after.legal_balls
    innings.extras_wides = state_after.extras_wides
    innings.extras_noballs = state_after.extras_noballs
    innings.extras_byes = state_after.extras_byes
    innings.extras_legbyes = state_after.extras_legbyes
    innings.is_completed = state_after.is_completed

    # Match lifecycle transitions.
    if match.status == MatchStatus.SCHEDULED:
        match.status = MatchStatus.LIVE

    if state_after.is_completed:
        if innings.innings_number == 1:
            match.target = state_after.runs + 1
            match.status = MatchStatus.INNINGS_BREAK
            # Create innings 2 row idempotently if missing.
            inn2_res = await session.execute(
                select(Innings).where(
                    Innings.match_id == match.id, Innings.innings_number == 2
                )
            )
            if inn2_res.scalar_one_or_none() is None:
                session.add(
                    Innings(
                        match_id=match.id,
                        innings_number=2,
                        batting_team=innings.bowling_team,
                        bowling_team=innings.batting_team,
                    )
                )
        else:
            match.status = MatchStatus.COMPLETED
            if state_after.completion_reason == "won_by_wickets":
                wickets_left = state_after.max_wickets - state_after.wickets
                suffix = "wicket" if wickets_left == 1 else "wickets"
                match.result_text = f"{innings.batting_team} won by {wickets_left} {suffix}"
            elif state_after.completion_reason == "tied":
                match.result_text = "Match tied"
            else:
                runs_margin = (match.target - 1) - state_after.runs if match.target else 0
                suffix = "run" if runs_margin == 1 else "runs"
                match.result_text = f"{innings.bowling_team} won by {runs_margin} {suffix}"

    await session.flush()

    event_payload = serialize_ball_event(
        delivery=delivery,
        innings=innings,
        match=match,
        state=state_after,
        pulse=pulse,
        player_names=player_names,
    )
    session.add(
        MatchEvent(
            match_id=match.id,
            seq=next_seq,
            event_type="ball",
            payload=event_payload,
        )
    )

    over_completed = norm.is_legal and (state_after.legal_balls % 6 == 0)
    completed_over: int | None = None
    completed_over_runs: int | None = None
    if over_completed:
        completed_over = over_number + 1  # 1-indexed matching prediction API contract
        completed_over_runs = sum(
            d.total_runs for d in all_deliveries if d.over_number == over_number
        )

    if commit:
        await session.commit()
        await session.refresh(delivery)

    return RecordedDeliveryResult(
        delivery=delivery,
        state=state_after,
        pulse=pulse,
        match_status=match.status,
        result_text=match.result_text,
        event_payload=event_payload,
        over_completed=over_completed,
        completed_over=completed_over,
        completed_over_runs=completed_over_runs,
    )


async def start_second_innings(
    session: AsyncSession, match_id: str, *, commit: bool = True
) -> Match:
    match_res = await session.execute(
        select(Match).where(Match.id == match_id).with_for_update()
    )
    match = match_res.scalar_one_or_none()
    if match is None:
        raise LookupError(f"Match '{match_id}' not found.")
    if match.status != MatchStatus.INNINGS_BREAK:
        raise ValueError("Match is not currently in innings break.")

    match.current_innings = 2
    match.status = MatchStatus.LIVE
    if commit:
        await session.commit()
        await session.refresh(match)
    return match


async def get_match_analytics(
    session: AsyncSession, match_id: str, innings_number: int | None = None
) -> dict[str, Any]:
    """Compute full scorecard + MatchPulse analytics strictly from stored DB rows."""
    match = await session.get(Match, match_id)
    if match is None:
        raise LookupError(f"Match '{match_id}' not found.")

    target_innings_num = innings_number or match.current_innings
    innings_res = await session.execute(
        select(Innings).where(
            Innings.match_id == match_id,
            Innings.innings_number == target_innings_num,
        )
    )
    innings = innings_res.scalar_one_or_none()
    if innings is None:
        raise LookupError(f"Innings {target_innings_num} not found for match '{match_id}'.")

    players_res = await session.execute(select(Player).where(Player.match_id == match_id))
    players = list(players_res.scalars().all())
    player_names = {p.id: p.name for p in players}

    deliveries_res = await session.execute(
        select(Delivery)
        .where(Delivery.innings_id == innings.id)
        .order_by(Delivery.seq.asc())
    )
    deliveries = list(deliveries_res.scalars().all())

    batting_ids = _batting_order(players, innings.batting_team)
    bowler_pool = _select_bowler_pool(players, innings.bowling_team)
    state = derive_innings_state(
        deliveries=deliveries,
        batting_order_ids=batting_ids,
        bowler_pool_ids=bowler_pool,
        overs_limit=match.overs_limit,
        target=match.target if innings.innings_number == 2 else None,
    )

    pulse = build_matchpulse_analytics(
        deliveries=deliveries,
        innings_number=innings.innings_number,
        overs_limit=match.overs_limit,
        target=match.target if innings.innings_number == 2 else None,
        current_runs=state.runs,
        current_wickets=state.wickets,
        legal_balls=state.legal_balls,
        max_wickets=state.max_wickets,
    )

    batting_card = [
        {**row.to_dict(), "name": player_names.get(row.player_id, "Unknown")}
        for row in state.batting_card
    ]
    bowling_card = [
        {**row.to_dict(), "name": player_names.get(row.player_id, "Unknown")}
        for row in state.bowling_card
    ]
    fall_of_wickets = [
        {**row, "name": player_names.get(row["player_id"], "Unknown")}
        for row in state.fall_of_wickets
    ]

    return {
        "match_id": match.id,
        "title": match.title,
        "status": match.status.value,
        "innings": innings.innings_number,
        "batting_team": innings.batting_team,
        "bowling_team": innings.bowling_team,
        "runs": state.runs,
        "wickets": state.wickets,
        "legal_balls": state.legal_balls,
        "overs": state.overs,
        "extras": {
            "wides": state.extras_wides,
            "noballs": state.extras_noballs,
            "byes": state.extras_byes,
            "legbyes": state.extras_legbyes,
            "total": state.extras_total,
        },
        "crr": state.crr,
        "rrr": state.rrr,
        "target": match.target,
        "result_text": match.result_text,
        "recent_balls": state.recent_balls,
        "batting_card": batting_card,
        "bowling_card": bowling_card,
        "fall_of_wickets": fall_of_wickets,
        "matchpulse": pulse,
        "latest_seq": match.latest_seq,
        "total_deliveries_recorded": len(deliveries),
    }

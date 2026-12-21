import uuid

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import dispose_engine, get_session_factory
from app.models.delivery import Delivery, ExtraType, MatchEvent
from app.models.match import Innings, Match, MatchStatus, Player, PlayerRole
from app.services.scoring_engine import DeliveryInput
from app.services.scoring_service import (
    get_match_analytics,
    record_delivery,
    start_second_innings,
)


@pytest.fixture
async def db_session() -> AsyncSession:
    session_factory = get_session_factory()
    async with session_factory() as session:
        yield session
    await dispose_engine()


async def _create_mini_match(db: AsyncSession, match_id: str, overs_limit: int = 1) -> Match:
    match = Match(
        id=match_id,
        title="Team Alpha vs Team Beta (Phase 2 Test)",
        team_a_name="Team Alpha",
        team_a_short="ALP",
        team_b_name="Team Beta",
        team_b_short="BET",
        venue="Test Ground",
        overs_limit=overs_limit,
        status=MatchStatus.LIVE,
        current_innings=1,
        is_demo=False,
        latest_seq=0,
    )
    db.add(match)
    await db.flush()

    for team, prefix in (("Team Alpha", "A"), ("Team Beta", "B")):
        for idx in range(1, 5):
            role = PlayerRole.BOWLER if idx >= 3 else PlayerRole.BATTER
            db.add(
                Player(
                    match_id=match_id,
                    team_name=team,
                    name=f"{prefix} Player {idx}",
                    role=role,
                    batting_order=idx,
                )
            )
    db.add(
        Innings(
            match_id=match_id,
            innings_number=1,
            batting_team="Team Alpha",
            bowling_team="Team Beta",
        )
    )
    await db.commit()
    return match


async def test_full_match_persistence_seq_and_matchpulse(db_session: AsyncSession) -> None:
    match_id = f"test_p2_{uuid.uuid4().hex[:8]}"
    try:
        await _create_mini_match(db_session, match_id, overs_limit=1)

        # 1st innings: 1 wide + 6 legal balls = 13 runs (target = 14)
        first_innings_balls = [
            DeliveryInput(extra_type=ExtraType.WIDE, extra_runs=1),  # seq 1
            DeliveryInput(runs_off_bat=4),  # seq 2
            DeliveryInput(runs_off_bat=0),  # seq 3
            DeliveryInput(is_wicket=True, dismissal_type="bowled"),  # seq 4
            DeliveryInput(runs_off_bat=6),  # seq 5
            DeliveryInput(extra_type=ExtraType.LEGBYE, extra_runs=1),  # seq 6
            DeliveryInput(runs_off_bat=1),  # seq 7 -> completes 1st innings
        ]
        results = []
        for ball in first_innings_balls:
            results.append(await record_delivery(db_session, match_id, ball))

        seqs = [r.delivery.seq for r in results]
        assert seqs == [1, 2, 3, 4, 5, 6, 7]
        assert results[-1].over_completed is True
        assert results[-1].completed_over == 1
        assert results[-1].completed_over_runs == 13
        assert results[-1].match_status == MatchStatus.INNINGS_BREAK
        assert results[-1].event_payload["type"] == "ball"
        assert results[-1].event_payload["seq"] == 7

        # Verify Match cannot accept deliveries during innings break
        with pytest.raises(ValueError):
            await record_delivery(db_session, match_id, DeliveryInput(runs_off_bat=1))

        # Verify MatchEvent replay rows match deliveries 1:1
        events = (
            await db_session.execute(
                select(MatchEvent).where(MatchEvent.match_id == match_id).order_by(MatchEvent.seq)
            )
        ).scalars().all()
        assert [e.seq for e in events] == [1, 2, 3, 4, 5, 6, 7]
        assert all(e.event_type == "ball" for e in events)

        # Verify analytics derived strictly from stored rows
        analytics_1 = await get_match_analytics(db_session, match_id, innings_number=1)
        assert analytics_1["runs"] == 13
        assert analytics_1["wickets"] == 1
        assert analytics_1["overs"] == "1.0"
        assert analytics_1["extras"]["wides"] == 1
        assert analytics_1["extras"]["legbyes"] == 1
        assert analytics_1["total_deliveries_recorded"] == 7
        assert analytics_1["matchpulse"]["is_official_stat"] is False
        assert len(analytics_1["matchpulse"]["series"]) == 7

        # Transition to 2nd innings and complete chase (target = 14)
        await start_second_innings(db_session, match_id)
        chase_balls = [
            DeliveryInput(runs_off_bat=6),  # seq 8
            DeliveryInput(runs_off_bat=4),  # seq 9
            DeliveryInput(runs_off_bat=4),  # seq 10 -> won by 3 wickets (4-player mini squad)
        ]
        chase_results = []
        for ball in chase_balls:
            chase_results.append(await record_delivery(db_session, match_id, ball))

        assert [r.delivery.seq for r in chase_results] == [8, 9, 10]
        assert chase_results[-1].match_status == MatchStatus.COMPLETED
        assert chase_results[-1].result_text == "Team Beta won by 3 wickets"

        # Verify total persisted deliveries & monotonic seq across innings
        all_d = (
            await db_session.execute(
                select(Delivery).where(Delivery.match_id == match_id).order_by(Delivery.seq)
            )
        ).scalars().all()
        assert [d.seq for d in all_d] == list(range(1, 11))

        # Cannot score after match completed
        with pytest.raises(ValueError):
            await record_delivery(db_session, match_id, DeliveryInput(runs_off_bat=1))
    finally:
        await db_session.execute(delete(Match).where(Match.id == match_id))
        await db_session.commit()

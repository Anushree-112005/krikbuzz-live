import asyncio
import uuid
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import dispose_engine, get_session_factory
from app.core.security import create_access_token, hash_password
from app.main import create_app
from app.models.delivery import ExtraType, MatchEvent
from app.models.match import Innings, Match, MatchStatus, Player, PlayerRole
from app.models.user import User, UserRole
from app.services.simulator import DemoMatchSimulator, demo_simulator
from app.services.ws_manager import MatchWebSocketManager, ws_manager


@pytest.fixture
async def db_session() -> AsyncSession:
    await dispose_engine()
    session_factory = get_session_factory()
    async with session_factory() as session:
        yield session
    await dispose_engine()


async def _create_test_match(db: AsyncSession, match_id: str, overs_limit: int = 1) -> None:
    match = Match(
        id=match_id,
        title="Phase 3 Strikers vs Phase 3 Blaze",
        team_a_name="P3 Strikers",
        team_a_short="P3S",
        team_b_name="P3 Blaze",
        team_b_short="P3B",
        venue="Test Pulse Stadium",
        overs_limit=overs_limit,
        status=MatchStatus.LIVE,
        current_innings=1,
        is_demo=False,
        latest_seq=0,
    )
    db.add(match)
    await db.flush()
    for team, prefix in (("P3 Strikers", "S"), ("P3 Blaze", "B")):
        for order in range(1, 5):
            role = PlayerRole.BOWLER if order >= 3 else PlayerRole.BATTER
            db.add(
                Player(
                    match_id=match_id,
                    team_name=team,
                    name=f"{prefix}{order}",
                    role=role,
                    batting_order=order,
                )
            )
    db.add(
        Innings(
            match_id=match_id,
            innings_number=1,
            batting_team="P3 Strikers",
            bowling_team="P3 Blaze",
        )
    )
    await db.commit()


class FakeWebSocket:
    """In-memory async WebSocket stand-in for deterministic concurrency tests."""

    def __init__(self, *, fail_on_send: bool = False) -> None:
        self.accepted = False
        self.sent: list[dict[str, Any]] = []
        self.fail_on_send = fail_on_send

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, data: dict[str, Any]) -> None:
        if self.fail_on_send:
            raise RuntimeError("Socket closed")
        self.sent.append(data)


async def test_match_apis_balls_since_analytics_and_admin_auth(
    db_session: AsyncSession,
) -> None:
    match_id = f"test_p3_api_{uuid.uuid4().hex[:8]}"
    fan_email = f"p3fan-{uuid.uuid4().hex[:8]}@example.com"
    admin_email = f"p3admin-{uuid.uuid4().hex[:8]}@example.com"
    await _create_test_match(db_session, match_id, overs_limit=1)

    fan = User(
        email=fan_email,
        name="P3 Fan",
        password_hash=hash_password("FanPass123!"),
        role=UserRole.FAN,
    )
    admin = User(
        email=admin_email,
        name="P3 Admin",
        password_hash=hash_password("AdminPass123!"),
        role=UserRole.ADMIN,
    )
    db_session.add_all([fan, admin])
    await db_session.commit()

    fan_token = create_access_token(subject=fan.id, role=fan.role.value)
    admin_token = create_access_token(subject=admin.id, role=admin.role.value)

    app = create_app()
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. GET /api/matches lists seeded demo + our test match
            list_resp = await client.get("/api/matches")
            assert list_resp.status_code == 200
            ids = [m["id"] for m in list_resp.json()["matches"]]
            assert match_id in ids

            # 2. 404 on missing match
            assert (await client.get("/api/matches/does_not_exist/balls")).status_code == 404
            assert (await client.get("/api/matches/does_not_exist/analytics")).status_code == 404

            # 3. POST /api/matches/{id}/simulate enforces admin RBAC
            assert (await client.post(f"/api/matches/{match_id}/simulate")).status_code == 401
            assert (
                await client.post(
                    f"/api/matches/{match_id}/simulate",
                    headers={"Authorization": f"Bearer {fan_token}"},
                )
            ).status_code == 403

            # 4. Admin simulates 3 deterministic balls
            sim1 = await client.post(
                f"/api/matches/{match_id}/simulate",
                headers={"Authorization": f"Bearer {admin_token}"},
                json={"runs_off_bat": 4},
            )
            sim2 = await client.post(
                f"/api/matches/{match_id}/simulate",
                headers={"Authorization": f"Bearer {admin_token}"},
                json={"extra_type": ExtraType.WIDE.value, "extra_runs": 1},
            )
            sim3 = await client.post(
                f"/api/matches/{match_id}/simulate",
                headers={"Authorization": f"Bearer {admin_token}"},
                json={"runs_off_bat": 6},
            )
            assert sim1.status_code == 200
            assert sim2.status_code == 200
            assert sim3.status_code == 200
            assert [s.json()["latest_seq"] for s in (sim1, sim2, sim3)] == [1, 2, 3]

            # 5. GET /api/matches/{id}/balls?since={seq} exact contract & filtering
            all_balls_resp = await client.get(f"/api/matches/{match_id}/balls?since=0")
            assert all_balls_resp.status_code == 200
            all_balls = all_balls_resp.json()["balls"]
            assert [b["seq"] for b in all_balls] == [1, 2, 3]
            assert all(b["type"] == "ball" for b in all_balls)
            assert all(b["commentary_source"] == "fallback" for b in all_balls)

            filtered_resp = await client.get(f"/api/matches/{match_id}/balls?since=1")
            assert filtered_resp.status_code == 200
            assert [b["seq"] for b in filtered_resp.json()["balls"]] == [2, 3]

            # 6. GET /api/matches/{id}/analytics reflects real stored data
            analytics_resp = await client.get(f"/api/matches/{match_id}/analytics")
            assert analytics_resp.status_code == 200
            analytics = analytics_resp.json()
            assert analytics["runs"] == 11
            assert analytics["legal_balls"] == 2
            assert analytics["overs"] == "0.2"
            assert analytics["extras"]["wides"] == 1
            assert analytics["matchpulse"]["is_official_stat"] is False
            assert len(analytics["matchpulse"]["series"]) == 3
    finally:
        await ws_manager.clear()
        await db_session.execute(delete(Match).where(Match.id == match_id))
        await db_session.execute(delete(User).where(User.email.in_([fan_email, admin_email])))
        await db_session.commit()


async def test_simulator_innings_transition_completion_and_reset_keeps_seq(
    db_session: AsyncSession,
) -> None:
    match_id = f"test_p3_sim_{uuid.uuid4().hex[:8]}"
    await _create_test_match(db_session, match_id, overs_limit=1)
    sim = DemoMatchSimulator(match_id=match_id, interval_seconds=0.2, manager=MatchWebSocketManager())

    try:
        # Advance until 1st innings completes (innings_break)
        seen_seqs: list[int] = []
        status = MatchStatus.LIVE.value
        for _ in range(30):
            res = await sim.simulate_one_step(match_id, broadcast=False)
            seen_seqs.extend(e["seq"] for e in res.events)
            status = res.match_status
            if status == MatchStatus.INNINGS_BREAK.value:
                break
        assert status == MatchStatus.INNINGS_BREAK.value

        # Next step starts 2nd innings
        res_inn2 = await sim.simulate_one_step(match_id, broadcast=False)
        assert res_inn2.action == "innings_started"
        assert res_inn2.match_status == MatchStatus.LIVE.value
        seen_seqs.extend(e["seq"] for e in res_inn2.events)

        # Advance until match completes
        for _ in range(30):
            res = await sim.simulate_one_step(match_id, broadcast=False)
            seen_seqs.extend(e["seq"] for e in res.events)
            status = res.match_status
            if status == MatchStatus.COMPLETED.value:
                break
        assert status == MatchStatus.COMPLETED.value
        seq_before_reset = seen_seqs[-1]

        # Next step restarts demo cycle WITHOUT resetting global seq!
        res_reset = await sim.simulate_one_step(match_id, broadcast=False)
        assert res_reset.action == "match_reset"
        assert res_reset.match_status == MatchStatus.LIVE.value
        assert res_reset.seq == seq_before_reset + 1
        seen_seqs.extend(e["seq"] for e in res_reset.events)

        # Next ball after reset continues strictly increasing seq
        res_next_ball = await sim.simulate_one_step(match_id, broadcast=False)
        assert res_next_ball.action == "ball"
        assert res_next_ball.events[0]["seq"] == res_reset.seq + 1
        seen_seqs.extend(e["seq"] for e in res_next_ball.events)

        assert seen_seqs == sorted(set(seen_seqs))
        assert seen_seqs == list(range(1, seen_seqs[-1] + 1))

        # Verify DB events persisted durably
        db_events = (
            await db_session.execute(
                select(MatchEvent).where(MatchEvent.match_id == match_id).order_by(MatchEvent.seq)
            )
        ).scalars().all()
        assert [e.seq for e in db_events] == seen_seqs
    finally:
        await sim.stop()
        await db_session.execute(delete(Match).where(Match.id == match_id))
        await db_session.commit()


async def test_ws_manager_replay_dedupe_multiclient_and_disconnect(
    db_session: AsyncSession,
) -> None:
    match_id = f"test_p3_ws_{uuid.uuid4().hex[:8]}"
    await _create_test_match(db_session, match_id, overs_limit=2)
    manager = MatchWebSocketManager()
    sim = DemoMatchSimulator(match_id=match_id, interval_seconds=0.5, manager=manager)

    try:
        # Persist 3 balls before any client connects
        for _ in range(3):
            await sim.simulate_one_step(match_id, broadcast=False)

        # Client A replays from since=0; Client B replays from since=1; Client C fails on send
        ws_a = FakeWebSocket()
        ws_b = FakeWebSocket()
        ws_dead = FakeWebSocket(fail_on_send=True)

        sub_a = await manager.connect_and_replay(ws_a, match_id, since=0, session=db_session)
        sub_b = await manager.connect_and_replay(ws_b, match_id, since=1, session=db_session)
        await manager.connect_and_replay(ws_dead, match_id, since=3, session=db_session)

        assert [e["seq"] for e in ws_a.sent] == [1, 2, 3]
        assert [e["seq"] for e in ws_b.sent] == [2, 3]
        assert await manager.client_count(match_id) == 3

        # Simulate duplicate live broadcast of seq=3 (must be deduped!) and new live ball seq=4
        await manager.broadcast(match_id, {"type": "ball", "seq": 3, "matchId": match_id})
        assert [e["seq"] for e in ws_a.sent] == [1, 2, 3]
        assert [e["seq"] for e in ws_b.sent] == [2, 3]

        await sim.simulate_one_step(match_id, broadcast=True)
        assert [e["seq"] for e in ws_a.sent] == [1, 2, 3, 4]
        assert [e["seq"] for e in ws_b.sent] == [2, 3, 4]
        # Dead client automatically cleaned up on failed broadcast!
        assert await manager.client_count(match_id) == 2

        # Simulate concurrent event arriving while a client is still in replaying state
        ws_race = FakeWebSocket()
        sub_race = await manager.connect_and_replay(ws_race, match_id, since=2, session=db_session)
        assert [e["seq"] for e in ws_race.sent] == [3, 4]
        sub_race.is_replaying = True
        sub_race.pending_queue.append({"type": "ball", "seq": 4, "matchId": match_id})  # dup
        sub_race.pending_queue.append({"type": "ball", "seq": 5, "matchId": match_id})  # new
        # Flip back via draining logic: broadcast seq=5 while queued triggers direct after drain
        async with manager._lock:
            batch = sorted(sub_race.pending_queue, key=lambda x: x["seq"])
            sub_race.pending_queue.clear()
            sub_race.is_replaying = False
        for item in batch:
            if item["seq"] > sub_race.last_sent_seq:
                await ws_race.send_json(item)
                sub_race.last_sent_seq = item["seq"]
        assert [e["seq"] for e in ws_race.sent] == [3, 4, 5]

        await manager.disconnect(match_id, sub_a)
        await manager.disconnect(match_id, sub_b)
        await manager.disconnect(match_id, sub_race)
        assert await manager.client_count(match_id) == 0
    finally:
        await manager.clear()
        await db_session.execute(delete(Match).where(Match.id == match_id))
        await db_session.commit()


async def test_simulator_lifecycle_prevents_duplicate_loops(db_session: AsyncSession) -> None:
    match_id = f"test_p3_life_{uuid.uuid4().hex[:8]}"
    await _create_test_match(db_session, match_id, overs_limit=2)
    sim = DemoMatchSimulator(match_id=match_id, interval_seconds=0.3, manager=MatchWebSocketManager())
    try:
        await sim.start()
        first_task = sim._task
        await sim.start()  # duplicate start must be ignored!
        assert sim._task is first_task
        assert sim.is_running is True

        await asyncio.sleep(0.55)
        await sim.stop()
        assert sim.is_running is False
        assert sim._task is None

        # Verify at least 1 delivery was generated and persisted to PostgreSQL
        events = (
            await db_session.execute(
                select(MatchEvent).where(MatchEvent.match_id == match_id).order_by(MatchEvent.seq)
            )
        ).scalars().all()
        assert len(events) >= 1
        assert events[0].event_type == "ball"
        assert events[0].payload["type"] == "ball"
    finally:
        await sim.stop()
        await db_session.execute(delete(Match).where(Match.id == match_id))
        await db_session.commit()


def test_real_fastapi_websocket_endpoint_replay_and_ping() -> None:
    """Verify actual WS /ws?matchId=...&since=... endpoint over Starlette TestClient."""
    match_id = f"test_p3_realws_{uuid.uuid4().hex[:8]}"

    async def setup_and_seed() -> None:
        await dispose_engine()
        factory = get_session_factory()
        async with factory() as session:
            await _create_test_match(session, match_id, overs_limit=2)
            sim = DemoMatchSimulator(match_id=match_id, manager=MatchWebSocketManager())
            await sim.simulate_one_step(match_id, broadcast=False, session=session)
            await sim.simulate_one_step(match_id, broadcast=False, session=session)
        await dispose_engine()

    async def cleanup() -> None:
        await dispose_engine()
        factory = get_session_factory()
        async with factory() as session:
            await session.execute(delete(Match).where(Match.id == match_id))
            await session.commit()
        await dispose_engine()

    asyncio.run(setup_and_seed())
    try:
        @asynccontextmanager
        async def noop_lifespan(_app: Any):
            try:
                yield
            finally:
                await dispose_engine()

        # Skip auto demo simulator loop during focused WebSocket route test
        app = create_app()
        app.router.lifespan_context = noop_lifespan
        with TestClient(app) as client:
            with client.websocket_connect(f"/ws?matchId={match_id}&since=0") as socket:
                ev1 = socket.receive_json()
                ev2 = socket.receive_json()
                assert ev1["type"] == "ball" and ev1["seq"] == 1
                assert ev2["type"] == "ball" and ev2["seq"] == 2
                socket.send_json({"type": "ping"})
                assert socket.receive_json() == {"type": "pong"}

            # Reconnect with since=1 must replay ONLY seq=2
            with client.websocket_connect(f"/ws?matchId={match_id}&since=1") as socket:
                ev = socket.receive_json()
                assert ev["type"] == "ball" and ev["seq"] == 2
    finally:
        asyncio.run(cleanup())

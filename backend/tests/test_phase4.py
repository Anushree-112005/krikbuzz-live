import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import dispose_engine, get_session_factory
from app.core.rate_limit import chat_rate_limiter
from app.core.security import create_access_token, hash_password
from app.main import create_app
from app.models.chat import ChatMessage
from app.models.delivery import ExtraType
from app.models.match import Innings, Match, MatchStatus, Player, PlayerRole
from app.models.user import User, UserRole
from app.services.chat_moderation import moderate_chat_rule_based
from app.services.predictions_service import score_completed_over, score_prediction_bucket
from app.services.scoring_engine import DeliveryInput
from app.services.simulator import demo_simulator
from app.services.ws_manager import ws_manager


@pytest.fixture
async def db_session() -> AsyncSession:
    await dispose_engine()
    await chat_rate_limiter.reset()
    session_factory = get_session_factory()
    async with session_factory() as session:
        yield session
    await chat_rate_limiter.reset()
    await ws_manager.clear()
    await dispose_engine()


async def _setup_match_and_users(db: AsyncSession, match_id: str, overs_limit: int = 2):
    match = Match(
        id=match_id,
        title="Phase 4 Royals vs Phase 4 Titans",
        team_a_name="P4 Royals",
        team_a_short="P4R",
        team_b_name="P4 Titans",
        team_b_short="P4T",
        venue="PredictX Arena",
        overs_limit=overs_limit,
        status=MatchStatus.LIVE,
        current_innings=1,
        is_demo=False,
        latest_seq=0,
    )
    db.add(match)
    await db.flush()
    for team, prefix in (("P4 Royals", "R"), ("P4 Titans", "T")):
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
            batting_team="P4 Royals",
            bowling_team="P4 Titans",
        )
    )

    suffix = uuid.uuid4().hex[:8]
    fan1 = User(
        email=f"p4fan1-{suffix}@example.com",
        name="Aanya Fan",
        password_hash=hash_password("Pass12345!"),
        role=UserRole.FAN,
    )
    fan2 = User(
        email=f"p4fan2-{suffix}@example.com",
        name="Kabir Fan",
        password_hash=hash_password("Pass12345!"),
        role=UserRole.FAN,
    )
    fan3 = User(
        email=f"p4fan3-{suffix}@example.com",
        name="Riya Fan",
        password_hash=hash_password("Pass12345!"),
        role=UserRole.FAN,
    )
    admin = User(
        email=f"p4admin-{suffix}@example.com",
        name="Match Admin",
        password_hash=hash_password("Pass12345!"),
        role=UserRole.ADMIN,
    )
    db.add_all([fan1, fan2, fan3, admin])
    await db.commit()
    return (fan1, fan2, fan3, admin)


class FakeWebSocket:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    async def accept(self) -> None:
        pass

    async def send_json(self, data: dict[str, Any]) -> None:
        self.sent.append(data)


def test_bucket_scoring_rules() -> None:
    assert score_prediction_bucket("0-5", 4) == ("0-5", 10, True)
    assert score_prediction_bucket("6-10", 4) == ("0-5", 3, False)
    assert score_prediction_bucket("11+", 4) == ("0-5", 0, False)
    assert score_prediction_bucket("6-10", 10) == ("6-10", 10, True)
    assert score_prediction_bucket("0-5", 10) == ("6-10", 3, False)
    assert score_prediction_bucket("11+", 10) == ("6-10", 3, False)
    assert score_prediction_bucket("11+", 14) == ("11+", 10, True)
    assert score_prediction_bucket("0-5", 14) == ("11+", 0, False)


def test_rule_based_moderation() -> None:
    assert moderate_chat_rule_based("What a brilliant cover drive!").allowed is True
    assert moderate_chat_rule_based("Come on Mumbai, defend this over!").allowed is True
    assert moderate_chat_rule_based("   ").allowed is False
    assert moderate_chat_rule_based("You are such an idiot").allowed is False
    assert moderate_chat_rule_based("sh1t shot bro").allowed is False
    assert moderate_chat_rule_based("free crypto join t.me/scam").allowed is False
    assert moderate_chat_rule_based("a" * 15).allowed is False


async def test_predictions_locking_scoring_idempotency_and_leaderboard(
    db_session: AsyncSession,
) -> None:
    match_id = f"test_p4_pred_{uuid.uuid4().hex[:8]}"
    fan1, fan2, fan3, admin = await _setup_match_and_users(db_session, match_id, overs_limit=2)
    t1 = create_access_token(fan1.id, fan1.role.value)
    t2 = create_access_token(fan2.id, fan2.role.value)
    t3 = create_access_token(fan3.id, fan3.role.value)
    t_admin = create_access_token(admin.id, admin.role.value)

    app = create_app()
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # Auth & role checks
            assert (
                await client.post(
                    f"/api/matches/{match_id}/predictions",
                    json={"innings": 1, "over": 1, "bucket": "0-5"},
                )
            ).status_code == 401
            assert (
                await client.post(
                    f"/api/matches/{match_id}/predictions",
                    headers={"Authorization": f"Bearer {t_admin}"},
                    json={"innings": 1, "over": 1, "bucket": "0-5"},
                )
            ).status_code == 403

            # Invalid bucket rejected (422)
            assert (
                await client.post(
                    f"/api/matches/{match_id}/predictions",
                    headers={"Authorization": f"Bearer {t1}"},
                    json={"innings": 1, "over": 1, "bucket": "12-15"},
                )
            ).status_code == 422

            # Submit predictions BEFORE over 1 begins: fan1="6-10" (exact), fan2="0-5" (adjacent), fan3="11+" (miss)
            for token, bucket in ((t1, "6-10"), (t2, "0-5"), (t3, "11+")):
                resp = await client.post(
                    f"/api/matches/{match_id}/predictions",
                    headers={"Authorization": f"Bearer {token}"},
                    json={"innings": 1, "over": 1, "bucket": bucket},
                )
                assert resp.status_code == 201
                assert resp.json()["status"] == "pending"

            # Duplicate prediction rejected (409)
            dup = await client.post(
                f"/api/matches/{match_id}/predictions",
                headers={"Authorization": f"Bearer {t1}"},
                json={"innings": 1, "over": 1, "bucket": "11+"},
            )
            assert dup.status_code == 409

            # Start over 1 with a WIDE (illegal ball) -> MUST lock over 1 immediately!
            await demo_simulator.simulate_one_step(
                match_id,
                delivery_input=DeliveryInput(extra_type=ExtraType.WIDE, extra_runs=1),
                broadcast=False,
            )
            locked = await client.post(
                f"/api/matches/{match_id}/predictions",
                headers={"Authorization": f"Bearer {t1}"},
                json={"innings": 1, "over": 1, "bucket": "6-10"},
            )
            assert locked.status_code == 422
            assert "locked" in locked.json()["detail"].lower()

            # Over 2 is still open! fan1 predicts "0-5" (exact -> 10), fan3 predicts "11+" (miss -> 0)
            ov2_ok = await client.post(
                f"/api/matches/{match_id}/predictions",
                headers={"Authorization": f"Bearer {t1}"},
                json={"innings": 1, "over": 2, "bucket": "0-5"},
            )
            assert ov2_ok.status_code == 201
            ov2_miss = await client.post(
                f"/api/matches/{match_id}/predictions",
                headers={"Authorization": f"Bearer {t3}"},
                json={"innings": 1, "over": 2, "bucket": "11+"},
            )
            assert ov2_miss.status_code == 201

            # Complete over 1: wide(1) + 6 legal singles(6) = 7 runs => bucket "6-10"
            for _ in range(6):
                await demo_simulator.simulate_one_step(
                    match_id,
                    delivery_input=DeliveryInput(runs_off_bat=1),
                    broadcast=False,
                )

            # Verify idempotency: scoring over 1 again returns [] and never double-awards!
            second_score = await score_completed_over(
                db_session, match_id=match_id, innings=1, over=1, actual_runs=7
            )
            assert second_score == []

            # Complete over 2: 6 dot balls = 0 runs => bucket "0-5" (fan1 streak -> 2, total -> 20)
            for _ in range(6):
                await demo_simulator.simulate_one_step(
                    match_id,
                    delivery_input=DeliveryInput(runs_off_bat=0),
                    broadcast=False,
                )

            lb_resp = await client.get(f"/api/matches/{match_id}/leaderboard")
            assert lb_resp.status_code == 200
            lb = lb_resp.json()["leaderboard"]
            assert len(lb) == 3

            # fan1: over1 exact(10) + over2 exact(10) = 20, 100%, streak=2
            assert lb[0]["rank"] == 1 and lb[0]["user_id"] == fan1.id
            assert lb[0]["total_points"] == 20
            assert lb[0]["accuracy"] == 100.0
            assert lb[0]["current_streak"] == 2

            # Tiebreak on 3 pts: fan2 (1 pred, 3 pts) vs fan3 (2 preds: over1 adj=3 + over2 miss=0 = 3 pts)
            by_user = {row["user_id"]: row for row in lb}
            assert by_user[fan2.id]["total_points"] == 3
            assert by_user[fan2.id]["total_predictions"] == 1
            assert by_user[fan2.id]["accuracy"] == 0.0
            assert by_user[fan2.id]["current_streak"] == 0

            assert by_user[fan3.id]["total_points"] == 3  # over1 adj=3 + over2 miss=0
            assert by_user[fan3.id]["total_predictions"] == 2
            assert by_user[fan3.id]["accuracy"] == 0.0
            assert by_user[fan3.id]["current_streak"] == 0

            # /predictions/me confirms exact 10, adjacent 3, and miss 0 stored in DB
            fan3_preds = await client.get(
                f"/api/matches/{match_id}/predictions/me",
                headers={"Authorization": f"Bearer {t3}"},
            )
            assert fan3_preds.status_code == 200
            assert [p["points_awarded"] for p in fan3_preds.json()["predictions"]] == [3, 0]

            # /predictions/me shows scored predictions
            my_preds = await client.get(
                f"/api/matches/{match_id}/predictions/me",
                headers={"Authorization": f"Bearer {t1}"},
            )
            assert my_preds.status_code == 200
            assert all(p["status"] == "scored" for p in my_preds.json()["predictions"])
    finally:
        await db_session.execute(delete(Match).where(Match.id == match_id))
        await db_session.execute(
            delete(User).where(User.id.in_([fan1.id, fan2.id, fan3.id, admin.id]))
        )
        await db_session.commit()


async def test_chat_persistence_impersonation_moderation_rate_limit_and_ws(
    db_session: AsyncSession,
) -> None:
    match_id = f"test_p4_chat_{uuid.uuid4().hex[:8]}"
    fan1, fan2, _fan3, _admin = await _setup_match_and_users(db_session, match_id, overs_limit=2)
    t1 = create_access_token(fan1.id, fan1.role.value)
    t2 = create_access_token(fan2.id, fan2.role.value)

    ws_client = FakeWebSocket()
    sub = await ws_manager.connect_and_replay(ws_client, match_id, since=0, session=db_session)

    app = create_app()
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. Unauthenticated blocked (401)
            assert (
                await client.post(
                    f"/api/matches/{match_id}/chat", json={"text": "hello"}
                )
            ).status_code == 401

            # 2. Approved message with fake impersonation fields -> uses JWT user strictly!
            ok = await client.post(
                f"/api/matches/{match_id}/chat",
                headers={"Authorization": f"Bearer {t1}"},
                json={"text": "What a start!", "user_id": fan2.id, "user_name": "Fake User"},
            )
            assert ok.status_code == 201
            data = ok.json()
            assert data["user_id"] == fan1.id
            assert data["user_name"] == fan1.name
            assert data["seq"] == 1

            # Broadcast arrived over existing WebSocket manager with type="chat"
            assert len(ws_client.sent) == 1
            assert ws_client.sent[0]["type"] == "chat"
            assert ws_client.sent[0]["seq"] == 1
            assert ws_client.sent[0]["user_id"] == fan1.id

            # Ball history endpoint MUST NOT include chat messages
            balls_resp = await client.get(f"/api/matches/{match_id}/balls?since=0")
            assert balls_resp.status_code == 200
            assert balls_resp.json()["balls"] == []

            # 3. Abusive message rejected with 422, NOT persisted, NOT broadcast
            abusive = await client.post(
                f"/api/matches/{match_id}/chat",
                headers={"Authorization": f"Bearer {t1}"},
                json={"text": "You are an idiot"},
            )
            assert abusive.status_code == 422
            assert len(ws_client.sent) == 1  # unchanged!

            # 4. Remaining quota for fan1 allows 3 more (total 5 hits in 10s incl. blocked), then 429!
            for idx in range(3):
                r = await client.post(
                    f"/api/matches/{match_id}/chat",
                    headers={"Authorization": f"Bearer {t1}"},
                    json={"text": f"Cheer #{idx + 1}!"},
                )
                assert r.status_code == 201

            rate_limited = await client.post(
                f"/api/matches/{match_id}/chat",
                headers={"Authorization": f"Bearer {t1}"},
                json={"text": "Too fast message"},
            )
            assert rate_limited.status_code == 429
            assert "Retry-After" in rate_limited.headers

            # Separate user fan2 is NOT affected by fan1's rate limit
            fan2_ok = await client.post(
                f"/api/matches/{match_id}/chat",
                headers={"Authorization": f"Bearer {t2}"},
                json={"text": "Great bowling!"},
            )
            assert fan2_ok.status_code == 201

            # 5. History returns only approved messages in chronological order (4 from fan1 + 1 from fan2 = 5)
            hist = await client.get(f"/api/matches/{match_id}/chat")
            assert hist.status_code == 200
            msgs = hist.json()["messages"]
            assert len(msgs) == 5
            assert all("idiot" not in m["text"].lower() for m in msgs)
            assert msgs[0]["text"] == "What a start!"
            assert msgs[-1]["text"] == "Great bowling!"

            # Confirm strictly increasing seq across all WS chat broadcasts
            seqs = [e["seq"] for e in ws_client.sent]
            assert seqs == [1, 2, 3, 4, 5]

            # Confirm persisted directly in PostgreSQL
            db_count = len(
                (
                    await db_session.execute(
                        select(ChatMessage).where(ChatMessage.match_id == match_id)
                    )
                )
                .scalars()
                .all()
            )
            assert db_count == 5
    finally:
        await ws_manager.disconnect(match_id, sub)
        await db_session.execute(delete(Match).where(Match.id == match_id))
        await db_session.execute(
            delete(User).where(User.id.in_([fan1.id, fan2.id, _fan3.id, _admin.id]))
        )
        await db_session.commit()

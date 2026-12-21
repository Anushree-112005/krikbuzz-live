import uuid

import httpx
import pytest
from fastapi import Depends
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.core.database import dispose_engine, get_session_factory
from app.core.security import decode_access_token, hash_password, verify_password
from app.main import create_app
from app.models.match import Innings, Match, Player
from app.models.user import User, UserRole
from app.seeds.demo_match import seed_demo_match


@pytest.fixture
async def db_session() -> AsyncSession:
    session_factory = get_session_factory()
    async with session_factory() as session:
        yield session
    await dispose_engine()


@pytest.fixture
async def app_client():
    app = create_app()

    # Temporary route strictly for verifying RBAC dependency in Phase 1 tests.
    @app.get("/api/_test/admin-only")
    async def admin_only(admin: User = Depends(require_admin)) -> dict[str, str]:
        return {"ok": "true", "email": admin.email}

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
    await dispose_engine()


async def test_health_endpoint(app_client: httpx.AsyncClient) -> None:
    response = await app_client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_password_hashing_roundtrip() -> None:
    hashed = hash_password("StrongPass!2026")
    assert hashed != "StrongPass!2026"
    assert verify_password("StrongPass!2026", hashed) is True
    assert verify_password("WrongPass!2026", hashed) is False


async def test_signup_login_me_and_rbac(
    app_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    fan_email = f"fan-{uuid.uuid4().hex[:8]}@example.com"
    admin_email = f"admin-{uuid.uuid4().hex[:8]}@example.com"
    created_emails = [fan_email, admin_email]

    try:
        # 1. Public signup assigns fan role even if caller passes extra role field
        signup_resp = await app_client.post(
            "/api/auth/signup",
            json={
                "email": fan_email,
                "password": "FanPassword123!",
                "name": "Priya Fan",
                "role": "admin",
            },
        )
        assert signup_resp.status_code == 201
        signup_data = signup_resp.json()
        assert "token" in signup_data
        assert signup_data["user"]["email"] == fan_email
        assert signup_data["user"]["name"] == "Priya Fan"
        assert signup_data["user"]["role"] == "fan"

        decoded = decode_access_token(signup_data["token"])
        assert decoded["sub"] == signup_data["user"]["id"]
        assert decoded["role"] == "fan"

        # 2. Duplicate signup rejected with 409
        dup_resp = await app_client.post(
            "/api/auth/signup",
            json={"email": fan_email, "password": "FanPassword123!", "name": "Priya Dup"},
        )
        assert dup_resp.status_code == 409

        # 3. Wrong password rejected with 401
        bad_login = await app_client.post(
            "/api/auth/login",
            json={"email": fan_email, "password": "WrongPassword!"},
        )
        assert bad_login.status_code == 401

        # 4. Valid login returns exact {token, user} shape
        login_resp = await app_client.post(
            "/api/auth/login",
            json={"email": fan_email, "password": "FanPassword123!"},
        )
        assert login_resp.status_code == 200
        login_data = login_resp.json()
        assert set(login_data.keys()) == {"token", "user"}
        fan_token = login_data["token"]

        # 5. /api/auth/me validates bearer token
        unauth_me = await app_client.get("/api/auth/me")
        assert unauth_me.status_code == 401

        bad_token_me = await app_client.get(
            "/api/auth/me", headers={"Authorization": "Bearer not-a-real-token"}
        )
        assert bad_token_me.status_code == 401

        me_resp = await app_client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {fan_token}"}
        )
        assert me_resp.status_code == 200
        assert me_resp.json()["email"] == fan_email

        # 6. RBAC: fan blocked from admin-only route (403)
        fan_admin_resp = await app_client.get(
            "/api/_test/admin-only", headers={"Authorization": f"Bearer {fan_token}"}
        )
        assert fan_admin_resp.status_code == 403

        # 7. RBAC: admin allowed
        admin_user = User(
            email=admin_email,
            name="Admin Tester",
            password_hash=hash_password("AdminPassword123!"),
            role=UserRole.ADMIN,
        )
        db_session.add(admin_user)
        await db_session.commit()

        admin_login = await app_client.post(
            "/api/auth/login",
            json={"email": admin_email, "password": "AdminPassword123!"},
        )
        assert admin_login.status_code == 200
        admin_token = admin_login.json()["token"]
        assert admin_login.json()["user"]["role"] == "admin"

        admin_ok = await app_client.get(
            "/api/_test/admin-only", headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert admin_ok.status_code == 200
        assert admin_ok.json()["email"] == admin_email
    finally:
        await db_session.execute(delete(User).where(User.email.in_(created_emails)))
        await db_session.commit()


async def test_demo_seed_is_idempotent(db_session: AsyncSession) -> None:
    # Use an isolated temporary match ID so a live running "demo" simulator never interferes.
    temp_match_id = f"test_seed_{uuid.uuid4().hex[:8]}"
    try:
        match_first = await seed_demo_match(db_session, match_id=temp_match_id)
        match_second = await seed_demo_match(db_session, match_id=temp_match_id)
        assert match_first.id == temp_match_id
        assert match_second.id == temp_match_id

        player_count = await db_session.scalar(
            select(func.count(Player.id)).where(Player.match_id == temp_match_id)
        )
        innings_count = await db_session.scalar(
            select(func.count(Innings.id)).where(Innings.match_id == temp_match_id)
        )
        assert player_count == 22
        assert innings_count == 1
    finally:
        await db_session.execute(delete(Match).where(Match.id == temp_match_id))
        await db_session.commit()

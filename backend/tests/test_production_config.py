"""Phase 7 tests: production configuration validation & security guardrails."""

import httpx
import pytest

from app.core.config import Settings, get_settings
from app.main import create_app


def _make_settings(**overrides) -> Settings:
    defaults = {
        "app_env": "production",
        "database_url": "postgresql+asyncpg://user:pass@db.example.com:5432/krikbuzz_live",
        "jwt_secret_key": "a" * 48,
        "cors_origins": "https://krikbuzz-live.vercel.app/",
    }
    defaults.update(overrides)
    return Settings(_env_file=None, **defaults)


def test_cors_origins_strips_whitespace_and_trailing_slashes() -> None:
    s = _make_settings(cors_origins=" https://a.vercel.app/ , https://b.example.com ")
    assert s.cors_origins_list == ["https://a.vercel.app", "https://b.example.com"]


def test_production_rejects_weak_jwt_secret() -> None:
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        _make_settings(jwt_secret_key="too-short").validate_production_settings()
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        _make_settings(jwt_secret_key="CHANGE_ME_" + "x" * 40).validate_production_settings()


def test_production_rejects_local_or_placeholder_database_url() -> None:
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        _make_settings(
            database_url="postgresql+asyncpg://postgres:secret@localhost:5432/krikbuzz_live"
        ).validate_production_settings()
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        _make_settings(
            database_url="postgresql+asyncpg://postgres:REPLACE_WITH_YOUR_POSTGRES_PASSWORD@db.example.com:5432/krikbuzz_live"
        ).validate_production_settings()


def test_production_rejects_wildcard_cors() -> None:
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        _make_settings(cors_origins="*").validate_production_settings()


async def test_production_disables_interactive_api_docs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+asyncpg://user:pass@db.example.com:5432/krikbuzz_live"
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "z" * 48)
    monkeypatch.setenv("CORS_ORIGINS", "https://krikbuzz-live.vercel.app")
    get_settings.cache_clear()
    try:
        app = create_app()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            assert (await client.get("/api/health")).status_code == 200
            assert (await client.get("/docs")).status_code == 404
            assert (await client.get("/redoc")).status_code == 404
            assert (await client.get("/openapi.json")).status_code == 404
    finally:
        get_settings.cache_clear()

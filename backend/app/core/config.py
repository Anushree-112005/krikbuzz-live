from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "development"
    app_name: str = "Krikbuzz Live API"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Must be provided via environment or backend/.env (no hardcoded credentials)
    database_url: str = ""

    # JWT settings (must be set in environment / .env)
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    # Optional seeded admin account (only seeded when both email & password are set)
    admin_email: str = ""
    admin_password: str = ""
    admin_name: str = "Match Admin"

    # AI configuration (Groq primary, Gemini configurable)
    ai_provider: Literal["groq", "gemini"] = "groq"
    groq_api_key: str = ""
    groq_model: str = "llama-3.1-8b-instant"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    ai_timeout_seconds: float = 2.5

    # Always-live simulator settings
    simulator_enabled: bool = True
    simulator_interval_seconds: float = 2.8
    demo_match_id: str = "demo"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if not value:
            return value
        url = value.strip()
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+asyncpg://", 1)
        if url.startswith("postgresql://") and not url.startswith("postgresql+asyncpg://"):
            return url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    def validate_production_settings(self) -> None:
        """Fail fast on unsafe or incomplete configuration when APP_ENV=production."""
        if not self.is_production:
            return

        errors: list[str] = []
        db_url = self.database_url.strip()
        if not db_url:
            errors.append("DATABASE_URL must be set in production.")
        elif any(token in db_url for token in ("CHANGE_ME", "REPLACE_WITH_YOUR_POSTGRES_PASSWORD")):
            errors.append("DATABASE_URL still contains a placeholder password.")
        elif any(host in db_url.lower() for host in ("@localhost", "@127.0.0.1", "@[::1]")):
            errors.append("Production DATABASE_URL must not point to a local PostgreSQL host.")

        secret = self.jwt_secret_key.strip()
        if not secret or "CHANGE_ME" in secret:
            errors.append("JWT_SECRET_KEY must be set to a strong secret in production.")
        elif len(secret) < 32:
            errors.append("JWT_SECRET_KEY must be at least 32 characters long in production.")

        origins = self.cors_origins_list
        if not origins:
            errors.append("CORS_ORIGINS must include the deployed frontend origin in production.")
        elif "*" in origins:
            errors.append("Wildcard '*' CORS_ORIGINS is not allowed in production with credentials.")

        if errors:
            raise RuntimeError("Invalid production configuration: " + " ".join(errors))


@lru_cache
def get_settings() -> Settings:
    return Settings()

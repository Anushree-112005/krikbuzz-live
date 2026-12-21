import asyncio
import sys

from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import dispose_engine, get_engine


async def check_connection() -> int:
    settings = get_settings()
    if not settings.database_url:
        print("ERROR: DATABASE_URL is not set in backend/.env or environment.")
        return 1

    if "CHANGE_ME" in settings.database_url or "REPLACE_WITH_YOUR_POSTGRES_PASSWORD" in settings.database_url:
        print("PENDING: Update the placeholder password in backend/.env with your local PostgreSQL password.")
        return 2

    try:
        engine = get_engine()
        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT current_database(), current_user, version()"))
            db_name, db_user, pg_version = result.one()
            print(f"OK: Connected to database='{db_name}' as user='{db_user}'")
            print(f"PostgreSQL: {pg_version}")
        return 0
    except Exception as exc:
        print(f"ERROR: Database connection failed: {type(exc).__name__}: {exc}")
        return 1
    finally:
        await dispose_engine()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(check_connection()))

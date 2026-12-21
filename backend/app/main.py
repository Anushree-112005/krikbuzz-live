from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import ai, auth, health, matches, social, ws
from app.core.config import get_settings
from app.core.database import dispose_engine, get_session_factory
from app.seeds.demo_match import seed_admin_user, seed_demo_match
from app.services.simulator import demo_simulator


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    if settings.simulator_enabled:
        session_factory = get_session_factory()
        async with session_factory() as session:
            await seed_demo_match(session, match_id=settings.demo_match_id)
            await seed_admin_user(session)
        await demo_simulator.start()
    try:
        yield
    finally:
        await demo_simulator.stop()
        await dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    settings.validate_production_settings()

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(matches.router)
    app.include_router(social.router)
    app.include_router(ai.router)
    app.include_router(ws.router)

    return app


app = create_app()

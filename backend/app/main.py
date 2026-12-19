"""ReferLoop FastAPI application entrypoint."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import BASE_DIR, settings
from app.database import SessionLocal
from app.routers import (
    auth,
    community,
    companies,
    discussions,
    feed,
    interviews,
    moderation,
    positions,
    referrals,
    reviews,
    safety,
    verifications,
)


def run_migrations() -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", settings.database_url)
    command.upgrade(cfg, "head")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if os.getenv("REFERLOOP_SKIP_STARTUP", "false").lower() != "true":
        from app.seed import seed
        from app.services import sweep_expired_memberships

        run_migrations()
        with SessionLocal() as db:
            if os.getenv("SEED_DEMO_DATA", "true").lower() == "true":
                seed(db)
            sweep_expired_memberships(db)
    yield


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    for r in (auth, companies, community, verifications, positions, referrals, reviews, discussions, feed, interviews, safety, moderation):
        app.include_router(r.router)

    @app.get("/api/health", tags=["Health"])
    def health():
        return {"status": "ok"}

    return app


app = create_app()

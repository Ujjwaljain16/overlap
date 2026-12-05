"""FastAPI app. Run from backend/:  uvicorn app.main:app --host 127.0.0.1 --port 8000"""

from __future__ import annotations

import json
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import BACKEND_DIR, Settings, load_settings
from app.db import connect, init_db


def seed_if_empty(settings: Settings) -> None:
    """A fresh clone has no database: build it from the committed snapshot, no network needed."""
    from pipeline.build import seed

    conn = connect(settings.db_path)
    try:
        init_db(conn)
        if conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0] == 0:
            snapshot = json.loads((BACKEND_DIR / "data" / "startups.json").read_text(encoding="utf-8"))
            seed(conn, snapshot["companies"])
    finally:
        conn.close()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        seed_if_empty(settings)
        yield

    app = FastAPI(title="Overlap", lifespan=lifespan)
    app.state.settings = settings
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_methods=["*"],
                       allow_headers=["*"])

    from app import data_api, outreach_api, people_api, profile_api

    for module in (profile_api, people_api, outreach_api, data_api):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()

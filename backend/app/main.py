"""FastAPI app. Run from backend/:  uvicorn app.main:app --host 127.0.0.1 --port 8000"""

from __future__ import annotations

import json
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import BACKEND_DIR, Settings, load_settings
from app.db import connect, init_db, transaction


def seed_if_empty(settings: Settings) -> None:
    """A fresh clone has no database: build it from the committed snapshot, no network needed."""
    from pipeline.build import seed

    conn = connect(settings.db_path)
    try:
        init_db(conn)
        snapshot = json.loads((BACKEND_DIR / "data" / "startups.json").read_text(encoding="utf-8"))
        if conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0] == 0:
            seed(conn, snapshot["companies"])
        else:
            refresh_shared_data(conn, snapshot["companies"])
    finally:
        conn.close()


def refresh_shared_data(conn, companies: list[dict]) -> dict[str, int]:
    """A deployed database was seeded once; keep its shared, read-only data in step with the committed files.

    Only what a redeploy can change cheaply and safely: the redacted email summaries (a new discovery run) and
    founder display names. One read of each; writes only for rows that differ. User data is never touched."""
    from pipeline.build import seed_email_summaries

    changed = {"names": 0, "email_summaries": 0}
    names = {p["slug"]: p["name"] for c in companies for p in c.get("people", [])}
    renames = [(names[r["slug"]], r["id"]) for r in conn.execute("SELECT id, slug, name FROM people").fetchall()
               if names.get(r["slug"]) and names[r["slug"]] != r["name"]]
    path = BACKEND_DIR / "data" / "email_summaries.json"
    if path.exists():
        wanted = json.loads(path.read_text(encoding="utf-8"))
        have = {r["slug"]: {"best_label": r["best_label"], "redacted": r["redacted"],
                            "summary": json.loads(r["summary"])}
                for r in conn.execute("SELECT p.slug, s.best_label, s.redacted, s.summary FROM email_summaries s "
                                      "JOIN people p ON p.id = s.person_id").fetchall()}
        stale = {k: v for k, v in wanted.items() if k in names} != {k: v for k, v in have.items() if k in names}
    else:
        stale = False
    if renames or stale:
        with transaction(conn):
            for name, pid in renames:
                conn.execute("UPDATE people SET name = ? WHERE id = ?", (name, pid))
            changed["names"] = len(renames)
            if stale:
                changed["email_summaries"] = seed_email_summaries(conn)
    return changed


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

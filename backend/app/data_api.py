"""The startup database as data: coverage numbers, companies with sources, settings and health."""

from __future__ import annotations

import sqlite3
from collections import Counter

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.config import Settings
from app.db import transaction
from app.deps import get_conn, get_public_conn, get_settings
from app.llm import LLM
from app.matching import load_founders
from app.people_api import current_alpha
from pipeline.build import BACKGROUND_KINDS

router = APIRouter(tags=["data"])


@router.get("/data/coverage")
def coverage(conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    founders = load_founders(conn)
    companies = {f.company["id"]: f for f in founders}

    def company_has(kind: str) -> int:
        return sum(1 for f in companies.values() if any(x["kind"] == kind for x in f.company_facts))

    def founder_has(*kinds: str) -> int:
        return sum(1 for f in founders if any(x["kind"] in kinds for x in f.facts))

    useful = sum(1 for f in founders
                 if {"product", "sector"} <= {x["kind"] for x in f.company_facts}
                 and (any(x["kind"] in BACKGROUND_KINDS for x in f.facts)
                      or any(x["kind"] == "talking_point" for x in f.company_facts)))
    sectors = Counter(x["value"] for f in companies.values() for x in f.company_facts if x["kind"] == "sector")
    sources = Counter(r["kind"] for r in conn.execute("SELECT kind FROM sources"))
    emails = Counter(r["best_label"] for r in conn.execute("SELECT best_label FROM email_summaries"))
    return {
        "companies": len(companies), "founders": len(founders),
        "facts": conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0],
        "sources": sum(sources.values()), "sources_by_kind": dict(sources), "sectors": dict(sectors),
        "companies_with": {k: company_has(k) for k in ("stage", "hiring", "talking_point", "domain")},
        "founders_with": {"education": founder_has("education"), "employer": founder_has("employer"),
                          "interest": founder_has("interest", "community"),
                          "minimum_useful": useful},
        "email_discovery": {"researched": sum(emails.values()), "by_label": dict(emails)},
    }


@router.get("/companies")
def companies(conn: sqlite3.Connection = Depends(get_conn)) -> list[dict]:  # noqa: B008
    out: dict[int, dict] = {}
    for f in load_founders(conn):
        c = out.setdefault(f.company["id"], {**f.company, "facts": f.company_facts, "people": []})
        c["people"].append({"id": f.id, "name": f.name, "role": f.role, "facts": f.facts})
    return sorted(out.values(), key=lambda c: c["name"].lower())


class SettingsIn(BaseModel):
    alpha: float = Field(ge=0, le=1)


@router.get("/settings")
def get_app_settings(conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    return {"alpha": current_alpha(conn, None)}


@router.put("/settings")
def put_app_settings(body: SettingsIn, conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    with transaction(conn):
        conn.execute("INSERT INTO settings(key, value) VALUES ('alpha', ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (str(body.alpha),))
    return {"alpha": body.alpha}


@router.get("/health")
def health(conn: sqlite3.Connection = Depends(get_public_conn),  # noqa: B008
           settings: Settings = Depends(get_settings)) -> dict:  # noqa: B008
    conn.execute("SELECT 1").fetchone()
    local = settings.auth_mode == "none"
    return {"db": "ok", "transport": settings.mail_transport, "auth": settings.auth_mode,
            "test_inbox": settings.test_inbox if local else None,
            "smtp_configured": bool(settings.smtp_user and settings.smtp_password),
            "llm": LLM(settings).name if LLM(settings).enabled else "off"}

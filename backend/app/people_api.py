"""Ranked founders and the per-founder dossier."""

from __future__ import annotations

import json
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

from app.compose import angles_for
from app.deps import get_conn
from app.matching import (
    DEFAULT_ALPHA,
    SHARED_POINTS,
    Founder,
    load_founders,
    load_user,
    rank,
    score,
    sector_label,
    tag_label,
)

router = APIRouter(tags=["people"])


def current_alpha(conn: sqlite3.Connection, alpha: float | None) -> float:
    if alpha is not None:
        return alpha
    row = conn.execute("SELECT value FROM settings WHERE key = 'alpha'").fetchone()
    return float(row["value"]) if row else DEFAULT_ALPHA


def _status_map(conn: sqlite3.Connection) -> dict[int, str]:
    return {r["person_id"]: r["status"] for r in conn.execute("SELECT person_id, status FROM outreach")}


def _drafts_map(conn: sqlite3.Connection) -> dict[int, int]:
    return {r["person_id"]: r["id"] for r in conn.execute("SELECT id, person_id FROM drafts")}


def _evidence_count(f: Founder) -> int:
    return len({s["url"] for fact in f.facts + f.company_facts for s in fact["sources"]})


def _values(facts: list[dict], kind: str) -> list[str]:
    return [x["value"] for x in facts if x["kind"] == kind]


def connections(scored: dict) -> list[dict]:
    """Short chips for the list view: what this user and founder share first, then why the company fits."""
    chips = []
    for s in scored["shared"] + scored["career"]:
        if s["state"] != "match":
            continue
        them = (s.get("founder_evidence") or {}).get("value", "")
        you = (s.get("user_evidence") or {}).get("value", "")
        label = {
            "institution": them,
            "employer": f"Ex-{them}",
            "interest": them,
            "city": them,
            "stack": you if you.lower() == tag_label(them).lower() else f"{you} · {tag_label(them)}",
            "domain": you if you.lower() == tag_label(them).lower() else f"{you} ↔ {tag_label(them)}",
            "sector": sector_label(them)[:1].upper() + sector_label(them)[1:],
            "stage": f"{them.title()} stage",
            "hiring": "Hiring",
        }.get(s["key"], s["label"])
        chips.append({"key": s["key"], "kind": "shared" if s["key"] in SHARED_POINTS else "career",
                      "label": label, "reason": s["reason"]})
    return chips


@router.get("/people")
def list_people(conn: sqlite3.Connection = Depends(get_conn),  # noqa: B008
                alpha: float | None = Query(default=None, ge=0, le=1),  # noqa: B008
                sector: str | None = None, stage: str | None = None,
                q: str | None = Query(default=None, max_length=80),  # noqa: B008
                contacted: bool | None = None) -> dict:
    a = current_alpha(conn, alpha)
    user = load_user(conn)
    statuses, drafts = _status_map(conn), _drafts_map(conn)
    rows = []
    for r in rank(user, load_founders(conn), a):
        f: Founder = r.pop("founder")
        sectors, stages = _values(f.company_facts, "sector"), _values(f.company_facts, "stage")
        if sector and sector not in sectors:
            continue
        if stage and stage not in stages:
            continue
        if q and q.lower() not in f"{f.name} {f.company['name']} {f.role}".lower():
            continue
        status = statuses.get(f.id)
        if contacted is not None and (status not in (None, "drafted")) != contacted:
            continue
        rows.append({
            "rank": r["rank"], "id": f.id, "name": f.name, "role": f.role,
            "company": {"name": f.company["name"], "slug": f.company["slug"]},
            "sectors": sectors, "stage": stages[0] if stages else None,
            "education": _values(f.facts, "education"), "employers": _values(f.facts, "employer"),
            "career_fit": r["career_fit"], "shared_background": r["shared_background"],
            "rank_score": r["rank_score"], "below_floor": r["below_floor"], "top_reason": r["top_reason"],
            "connections": connections(r),
            "known_signals": r["known_signals"], "total_signals": r["total_signals"],
            "evidence_count": _evidence_count(f), "status": status, "draft_id": drafts.get(f.id),
        })
    return {"alpha": a, "profile_facts": len(user.facts), "people": rows}


@router.get("/people/{person_id}")
def dossier(person_id: int, conn: sqlite3.Connection = Depends(get_conn),  # noqa: B008
            alpha: float | None = Query(default=None, ge=0, le=1)) -> dict:  # noqa: B008
    found = load_founders(conn, person_id)
    if not found:
        raise HTTPException(404, "No such person")
    f = found[0]
    a = current_alpha(conn, alpha)
    scored = score(load_user(conn), f, a)
    outreach = conn.execute("SELECT status, follow_up_on, notes FROM outreach WHERE person_id = ?",
                            (person_id,)).fetchone()
    summary = conn.execute("SELECT best_label, redacted, summary FROM email_summaries WHERE person_id = ?",
                           (person_id,)).fetchone()
    return {
        "id": f.id, "name": f.name, "role": f.role,
        "company": {**f.company, "facts": f.company_facts},
        "facts": f.facts,
        "score": scored,
        "angles": angles_for(scored, f),
        "connections": connections(scored),
        "email": ({"label": summary["best_label"], "redacted": summary["redacted"],
                   "summary": json.loads(summary["summary"])} if summary else
                  {"label": "not_researched", "redacted": None,
                   "summary": {"note": "Email discovery hasn't been run for this founder."}}),
        "outreach": dict(outreach) if outreach else None,
        "draft_id": _drafts_map(conn).get(f.id),
        "evidence_count": _evidence_count(f),
    }

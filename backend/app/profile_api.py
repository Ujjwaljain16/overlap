"""The user's background: CV upload or pasted profile -> proposed facts -> user confirms -> saved."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field, field_validator

from app.auth import Identity, current_user
from app.config import Settings
from app.cv import MAX_BYTES, CVError, document_to_text, extract_facts
from app.cv_ai import ai_facts, merge
from app.db import connect, is_postgres, now, transaction
from app.deps import get_conn, get_llm, get_settings
from app.llm import LLM

router = APIRouter(tags=["profile"])

FactKind = Literal["education", "employer", "project", "skill", "interest", "city", "headline"]
SECTORS = ("ai", "devtools", "saas", "fintech")
STAGES = ("early", "growth", "late")


class ProfileFact(BaseModel):
    kind: FactKind
    value: str = Field(min_length=1, max_length=200)
    excerpt: str | None = Field(default=None, max_length=600)
    section: str | None = Field(default=None, max_length=40)
    origin: Literal["cv", "manual"] = "manual"


class Answers(BaseModel):
    target_roles: list[str] = Field(default_factory=list, max_length=5)
    target_sectors: list[Literal["ai", "devtools", "saas", "fintech"]] = Field(default_factory=list)
    stages: list[Literal["early", "growth", "late"]] = Field(default_factory=list)
    city: str = Field(default="", max_length=60)
    headline: str = Field(default="", max_length=160)
    interests: list[str] = Field(default_factory=list, max_length=15)

    @field_validator("target_roles", "interests")
    @classmethod
    def short_items(cls, items: list[str]) -> list[str]:
        cleaned = [i.strip() for i in items if i.strip()]
        if any(len(i) > 120 for i in cleaned):
            raise ValueError("each role or interest must be at most 120 characters")
        return cleaned


class ProfileIn(BaseModel):
    name: str = Field(default="", max_length=80)
    email: str = Field(default="", max_length=120)
    answers: Answers = Field(default_factory=Answers)
    facts: list[ProfileFact] = Field(default_factory=list, max_length=200)

    @field_validator("email")
    @classmethod
    def email_shape(cls, v: str) -> str:
        if v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("not an email address")
        return v


class TextIn(BaseModel):
    text: str = Field(min_length=20, max_length=60_000)


def read_profile(conn: sqlite3.Connection) -> dict:
    row = conn.execute("SELECT name, email, answers, cv_text, updated_at FROM profile WHERE id = 1").fetchone()
    facts = [dict(r) for r in conn.execute(
        "SELECT id, kind, value, excerpt, section, origin, confirmed FROM profile_facts ORDER BY id")]
    if not row:
        return {"exists": False, "name": "", "email": "", "answers": Answers().model_dump(), "facts": [],
                "has_cv": False, "updated_at": None}
    return {"exists": True, "name": row["name"], "email": row["email"], "answers": json.loads(row["answers"]),
            "facts": facts, "has_cv": bool(row["cv_text"]), "updated_at": row["updated_at"]}


def _store_cv_text(conn: sqlite3.Connection, text: str) -> None:
    with transaction(conn):
        conn.execute("INSERT INTO profile(id, cv_text, updated_at) VALUES (1, ?, ?) "
                     "ON CONFLICT(user_id) DO UPDATE SET cv_text = excluded.cv_text, updated_at = excluded.updated_at",
                     (text, now()))


def _proposal(text: str, llm: LLM, from_file: bool = False) -> dict:
    result = extract_facts(text)
    if not result["scanned"]:
        extra, result["ai"] = ai_facts(llm, text)
        result["facts"] = merge(result["facts"], extra)
    if result["scanned"] and from_file and not result["facts"]:
        result["message"] = ("We couldn't read text from this file (a scanned PDF?). Paste your CV as text "
                             "instead, or enter your details below.")
    elif not result["facts"]:
        result["message"] = "We read the text but found no sections we recognise. Add your details manually."
    else:
        result["message"] = f"Found {len(result['facts'])} facts. Check each one before saving."
    for f in result["facts"]:
        f["origin"] = "cv"
    return result


@router.get("/profile")
def get_profile(conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    return read_profile(conn)


@router.post("/profile/cv")
async def upload_cv(file: UploadFile, conn: sqlite3.Connection = Depends(get_conn),  # noqa: B008
                    llm: LLM = Depends(get_llm)) -> dict:  # noqa: B008
    data = await file.read(MAX_BYTES + 1)
    try:
        text = document_to_text(data, file.filename or "")
    except CVError as exc:
        raise HTTPException(400, str(exc)) from exc
    _store_cv_text(conn, text)
    return _proposal(text, llm, from_file=True)


@router.post("/profile/text")
def paste_profile(body: TextIn, conn: sqlite3.Connection = Depends(get_conn),  # noqa: B008
                  llm: LLM = Depends(get_llm)) -> dict:  # noqa: B008
    """For people without a CV file: paste a profile or CV as text."""
    _store_cv_text(conn, body.text)
    return _proposal(body.text, llm)


@router.put("/profile")
def save_profile(body: ProfileIn, conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    a = body.answers
    derived = [{"kind": "interest", "value": i, "excerpt": "Your answer: interests"} for i in a.interests]
    if a.city:
        derived.append({"kind": "city", "value": a.city, "excerpt": "Your answer: city"})
    if a.headline:
        derived.append({"kind": "headline", "value": a.headline, "excerpt": "Your answer: about you"})
    with transaction(conn):
        conn.execute("INSERT INTO profile(id, name, email, answers, updated_at) VALUES (1, ?, ?, ?, ?) "
                     "ON CONFLICT(user_id) DO UPDATE SET name = excluded.name, email = excluded.email, "
                     "answers = excluded.answers, updated_at = excluded.updated_at",
                     (body.name, body.email, a.model_dump_json(), now()))
        conn.execute("DELETE FROM profile_facts")
        seen = set()
        for f in [x.model_dump() for x in body.facts if x.kind not in ("city", "headline")] + \
                 [{**d, "section": "answers", "origin": "answer"} for d in derived]:
            key = (f["kind"], f["value"].strip().lower())
            if key in seen:
                continue
            seen.add(key)
            conn.execute("INSERT INTO profile_facts(kind, value, excerpt, section, origin, confirmed) "
                         "VALUES (?, ?, ?, ?, ?, 1)",
                         (f["kind"], f["value"].strip(), f.get("excerpt"), f.get("section"), f["origin"]))
    return read_profile(conn)


@router.delete("/profile")
def reset_profile(conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    """Removes everything personal: profile, facts, drafts, test deliveries (with their raw messages),
    outreach state and the event timeline."""
    with transaction(conn):
        for table in ("deliveries", "drafts", "events", "outreach", "profile_facts", "profile"):
            conn.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed table names
    return {"reset": True}


@router.delete("/account")
def delete_account(conn: sqlite3.Connection = Depends(get_conn),  # noqa: B008
                   settings: Settings = Depends(get_settings),  # noqa: B008
                   who: Identity = Depends(current_user)) -> dict:  # noqa: B008
    """Everything the user made, then the sign-in itself. Usage counters stay (they hold no text) but lose the
    link to the user, so today's global AI ceiling still adds up."""
    if settings.auth_mode == "none":
        raise HTTPException(400, "The local app has no account; use Reset profile instead")
    with transaction(conn):
        for table in ("deliveries", "drafts", "events", "outreach", "profile_facts", "profile", "settings"):
            conn.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed table names; RLS limits it to this user
    if not is_postgres(settings.db_path):
        with transaction(conn):
            conn.execute("UPDATE ai_calls SET user_id = 'deleted' WHERE user_id = ?", (who.user_id,))
        return {"deleted": True}
    # The app's own role can't touch auth.users or other people's usage rows; the owner connection can.
    admin = connect(settings.db_path)
    try:
        with transaction(admin):
            admin.execute("UPDATE ai_calls SET user_id = 'deleted' WHERE user_id = ?", (who.user_id,))
            admin.execute("DELETE FROM auth.users WHERE id::text = ?", (who.user_id,))
    finally:
        admin.close()
    return {"deleted": True}

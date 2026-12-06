"""Drafts, test deliveries and the (simulated) outreach pipeline.

Delivery and outreach status are separate on purpose: a test delivery never marks anyone as contacted.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, date, datetime, timedelta
from email import message_from_string
from email import policy as email_policy
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from app.auth import Identity, current_user, recipient_for
from app.compose import _first_name, angles_for
from app.config import Settings
from app.db import now, transaction
from app.deps import get_conn, get_llm, get_settings
from app.grounded import generate
from app.llm import LLM
from app.mailer import build_message, deliver
from app.matching import load_founders, load_user, score
from app.people_api import current_alpha
from app.profile_api import read_profile

router = APIRouter(tags=["outreach"])
FOLLOW_UP_DAYS = 5

Status = Literal["drafted", "sent", "replied", "call_booked", "closed", "no_reply"]
TRANSITIONS: dict[str | None, set[str]] = {
    None: {"drafted"},
    "drafted": {"sent", "closed"},
    "sent": {"replied", "no_reply", "closed"},
    "no_reply": {"replied", "closed"},
    "replied": {"call_booked", "closed"},
    "call_booked": {"closed"},
    "closed": set(),
}
# Menus list the next steps in pipeline order ("Sent" before "Closed"), not alphabetically.
PIPELINE_ORDER = ["drafted", "sent", "replied", "no_reply", "call_booked", "closed"]


class DraftIn(BaseModel):
    person_id: int
    angle_id: str | None = Field(default=None, max_length=20)
    replace: bool = False
    confirm_overwrite_edits: bool = False


class BulkIn(BaseModel):
    person_ids: list[int] = Field(min_length=1, max_length=100)


class DraftEdit(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)


class RegenerateIn(BaseModel):
    angle_id: str | None = Field(default=None, max_length=20)
    confirm_overwrite_edits: bool = False


class SendIn(BaseModel):
    # Anything else the client sends (e.g. a "to" address) is ignored: the recipient is fixed server-side.
    model_config = ConfigDict(extra="ignore")
    idempotency_key: str = Field(min_length=8, max_length=80)


class StatusIn(BaseModel):
    to: Status


class OutreachEdit(BaseModel):
    notes: str | None = Field(default=None, max_length=2000)
    follow_up_on: date | None = None


def log_event(conn: sqlite3.Connection, person_id: int, kind: str, detail: str = "") -> None:
    conn.execute("INSERT INTO events(person_id, kind, detail, at) VALUES (?, ?, ?, ?)",
                 (person_id, kind, detail, now()))


def _draft_row(conn: sqlite3.Connection, draft_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM drafts WHERE id = ?", (draft_id,)).fetchone()
    if not row:
        raise HTTPException(404, "No such draft")
    return row


def _draft_out(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    person = conn.execute("SELECT p.id, p.name, p.role, c.name AS company FROM people p "
                          "JOIN companies c ON c.id = p.company_id WHERE p.id = ?", (row["person_id"],)).fetchone()
    status = conn.execute("SELECT status FROM outreach WHERE person_id = ?", (row["person_id"],)).fetchone()
    deliveries = [dict(d) for d in conn.execute(
        "SELECT id, transport, delivered_to, status, error, at FROM deliveries WHERE draft_id = ? ORDER BY id",
        (row["id"],))]
    stored = json.loads(row["angle"])
    return {"id": row["id"], "person": dict(person), "angle": stored["angle"], "variant": stored["variant"],
            "ai": stored.get("ai"),
            "subject": row["subject"], "body": row["body"], "facts_used": json.loads(row["facts_used"]),
            "generator": row["generator"], "edited": bool(row["edited"]), "created_at": row["created_at"],
            "updated_at": row["updated_at"], "status": status["status"] if status else None,
            "deliveries": deliveries}


def _generate(conn: sqlite3.Connection, llm: LLM, person_id: int, angle_id: str | None,
              variant: int) -> dict:
    found = load_founders(conn, person_id)
    if not found:
        raise HTTPException(404, "No such person")
    founder, user = found[0], load_user(conn)
    angles = angles_for(score(user, founder, current_alpha(conn, None)), founder)
    if not angles:
        raise HTTPException(422, "Not enough known about this company to write an email")
    angle = next((a for a in angles if a["id"] == angle_id), None) if angle_id else angles[0]
    if angle is None:
        raise HTTPException(422, f"Angle '{angle_id}' isn't supported for this founder")
    email = generate(llm, user, founder, angle, read_profile(conn), variant)
    return {"angle": angle, "variant": variant, **email}


def _stored_angle(g: dict) -> str:
    return json.dumps({"angle": g["angle"], "variant": g["variant"], "ai": g["ai"]})


def _create(conn: sqlite3.Connection, llm: LLM, person_id: int, angle_id: str | None) -> int:
    g = _generate(conn, llm, person_id, angle_id, 0)
    t = now()
    with transaction(conn):
        cur = conn.execute(
            "INSERT INTO drafts(person_id, angle, subject, body, facts_used, generator, edited, created_at, "
            "updated_at) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)",
            (person_id, _stored_angle(g), g["subject"], g["body"], json.dumps(g["facts_used"]), g["generator"], t, t))
        if not conn.execute("SELECT 1 FROM outreach WHERE person_id = ?", (person_id,)).fetchone():
            conn.execute("INSERT INTO outreach(person_id, status, updated_at) VALUES (?, 'drafted', ?)", (person_id, t))
            log_event(conn, person_id, "status", "drafted")
        log_event(conn, person_id, "draft_created", g["angle"]["label"])
    return cur.lastrowid


def _overwrite(conn: sqlite3.Connection, llm: LLM, row: sqlite3.Row, angle_id: str | None,
               confirm: bool) -> None:
    if row["edited"] and not confirm:
        raise HTTPException(409, "This draft has your edits. Confirm to replace them.")
    stored = json.loads(row["angle"])
    g = _generate(conn, llm, row["person_id"], angle_id or stored["angle"]["id"], stored["variant"] + 1)
    with transaction(conn):
        conn.execute("UPDATE drafts SET angle = ?, subject = ?, body = ?, facts_used = ?, generator = ?, "
                     "edited = 0, updated_at = ? WHERE id = ?",
                     (_stored_angle(g), g["subject"], g["body"], json.dumps(g["facts_used"]), g["generator"], now(),
                      row["id"]))
        log_event(conn, row["person_id"], "draft_regenerated", g["angle"]["label"])


@router.post("/drafts")
def create_draft(body: DraftIn, conn: sqlite3.Connection = Depends(get_conn),  # noqa: B008
                 llm: LLM = Depends(get_llm)) -> dict:  # noqa: B008
    existing = conn.execute("SELECT * FROM drafts WHERE person_id = ?", (body.person_id,)).fetchone()
    if existing and not body.replace:
        raise HTTPException(409, "A draft already exists for this person")
    if existing:
        _overwrite(conn, llm, existing, body.angle_id, body.confirm_overwrite_edits)
        return _draft_out(conn, _draft_row(conn, existing["id"]))
    return _draft_out(conn, _draft_row(conn, _create(conn, llm, body.person_id, body.angle_id)))


@router.post("/drafts/bulk")
def bulk_drafts(body: BulkIn, conn: sqlite3.Connection = Depends(get_conn),  # noqa: B008
                llm: LLM = Depends(get_llm)) -> dict:  # noqa: B008
    """Uses each founder's strongest angle. Founders who already have a draft are skipped, never overwritten."""
    created, skipped = [], []
    for pid in dict.fromkeys(body.person_ids):
        if conn.execute("SELECT 1 FROM drafts WHERE person_id = ?", (pid,)).fetchone():
            skipped.append(pid)
            continue
        try:
            created.append(_create(conn, llm, pid, None))
        except HTTPException:
            skipped.append(pid)
    return {"created": created, "skipped": skipped}


@router.get("/drafts")
def list_drafts(conn: sqlite3.Connection = Depends(get_conn)) -> list[dict]:  # noqa: B008
    return [_draft_out(conn, r) for r in conn.execute("SELECT * FROM drafts ORDER BY updated_at DESC")]


@router.get("/drafts/{draft_id}")
def get_draft(draft_id: int, conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    return _draft_out(conn, _draft_row(conn, draft_id))


@router.patch("/drafts/{draft_id}")
def edit_draft(draft_id: int, body: DraftEdit, conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    row = _draft_row(conn, draft_id)
    with transaction(conn):
        conn.execute("UPDATE drafts SET subject = ?, body = ?, edited = 1, updated_at = ? WHERE id = ?",
                     (body.subject, body.body, now(), draft_id))
        log_event(conn, row["person_id"], "draft_edited")
    return _draft_out(conn, _draft_row(conn, draft_id))


@router.post("/drafts/{draft_id}/regenerate")
def regenerate(draft_id: int, body: RegenerateIn, conn: sqlite3.Connection = Depends(get_conn),  # noqa: B008
               llm: LLM = Depends(get_llm)) -> dict:  # noqa: B008
    _overwrite(conn, llm, _draft_row(conn, draft_id), body.angle_id, body.confirm_overwrite_edits)
    return _draft_out(conn, _draft_row(conn, draft_id))


def _intended_for(conn: sqlite3.Connection, person_id: int) -> str:
    r = conn.execute("SELECT p.name, c.name AS company FROM people p JOIN companies c ON c.id = p.company_id "
                     "WHERE p.id = ?", (person_id,)).fetchone()
    return f"{r['name']}, {r['company']}"


def _real_sends_today(conn: sqlite3.Connection) -> int:
    """Test emails that went (or tried to go) out today. Row-level security keeps this to the user's own rows."""
    day = datetime.now(UTC).date().isoformat()
    return conn.execute("SELECT COUNT(*) FROM deliveries WHERE at >= ? AND transport != 'capture'",
                        (day,)).fetchone()[0]


@router.post("/drafts/{draft_id}/test-send")
def test_send(draft_id: int, body: SendIn, conn: sqlite3.Connection = Depends(get_conn),  # noqa: B008
              settings: Settings = Depends(get_settings),  # noqa: B008
              who: Identity = Depends(current_user)) -> dict:  # noqa: B008
    row = _draft_row(conn, draft_id)
    intended = _intended_for(conn, row["person_id"])
    to, why = recipient_for(settings, who)
    if to and settings.auth_mode != "none" and _real_sends_today(conn) >= settings.send_user_daily_limit:
        to, why = None, (f"you've used today's {settings.send_user_daily_limit} test emails, so this one stays in "
                         "the outbox; the allowance resets at midnight UTC")
    transport = settings.mail_transport if to else "capture"
    # Reserve the key first so a double click can't produce two deliveries.
    with transaction(conn):
        prior = conn.execute("SELECT * FROM deliveries WHERE idempotency_key = ?", (body.idempotency_key,)).fetchone()
        if prior is None:
            cur = conn.execute(
                "INSERT INTO deliveries(draft_id, idempotency_key, transport, delivered_to, intended_for, status, at) "
                "VALUES (?, ?, ?, ?, ?, 'pending', ?)",
                (draft_id, body.idempotency_key, transport, to or "outbox only", intended, now()))
            delivery_id = cur.lastrowid
    if prior is not None:
        if prior["draft_id"] != draft_id:
            raise HTTPException(409, "That idempotency key was used for another draft")
        return {**dict(prior), "duplicate": True}

    msg = build_message(settings, row["subject"], row["body"], intended, to or "outbox-only@overlap.invalid")
    status, error = deliver(settings, msg, transport)
    with transaction(conn):
        conn.execute("UPDATE deliveries SET status = ?, error = ?, raw_message = ?, at = ? WHERE id = ?",
                     (status, error, msg.as_string(), now(), delivery_id))
        log_event(conn, row["person_id"], "test_delivery", f"{status} via {transport} ({why})")
    result = dict(conn.execute("SELECT * FROM deliveries WHERE id = ?", (delivery_id,)).fetchone())
    return {**result, "duplicate": False, "recipient_note": why}


@router.get("/drafts/{draft_id}/eml")
def export_eml(draft_id: int, conn: sqlite3.Connection = Depends(get_conn),  # noqa: B008
               settings: Settings = Depends(get_settings)) -> Response:  # noqa: B008
    row = _draft_row(conn, draft_id)
    msg = build_message(settings, row["subject"], row["body"], _intended_for(conn, row["person_id"]),
                        settings.test_inbox if settings.auth_mode == "none" else "you@example.com")
    return Response(msg.as_bytes(), media_type="message/rfc822",
                    headers={"Content-Disposition": f'attachment; filename="overlap-draft-{draft_id}.eml"'})


@router.get("/outbox")
def outbox(conn: sqlite3.Connection = Depends(get_conn)) -> list[dict]:  # noqa: B008
    rows = [dict(r) for r in conn.execute(
        "SELECT d.id, d.draft_id, d.transport, d.delivered_to, d.intended_for, d.status, d.error, d.raw_message, "
        "d.at FROM deliveries d ORDER BY d.id DESC")]
    for r in rows:
        r["readable"] = _readable(r["raw_message"])
    return rows


def _readable(raw: str | None) -> str | None:
    """The message as a person reads it: key headers plus the decoded body (no quoted-printable soft breaks)."""
    if not raw:
        return None
    msg = message_from_string(raw, policy=email_policy.default)
    head = "\n".join(f"{k}: {msg[k]}" for k in ("To", "From", "Subject", "Date") if msg[k])
    part = msg.get_body(preferencelist=("plain",)) if msg.is_multipart() else msg
    return f"{head}\n\n{part.get_content() if part else ''}"


@router.get("/outreach")
def pipeline(conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    rows = [dict(r) for r in conn.execute(
        "SELECT o.person_id, o.status, o.follow_up_on, o.notes, o.updated_at, p.name, p.role, c.name AS company, "
        "d.id AS draft_id FROM outreach o JOIN people p ON p.id = o.person_id JOIN companies c ON c.id = p.company_id "
        "LEFT JOIN drafts d ON d.person_id = o.person_id ORDER BY o.updated_at DESC")]
    reached = {stage: conn.execute("SELECT COUNT(DISTINCT person_id) FROM events WHERE kind = 'status' AND detail = ?",
                                   (stage,)).fetchone()[0]
               for stage in ("drafted", "sent", "replied", "call_booked")}
    today = date.today().isoformat()
    due = [r for r in rows if r["follow_up_on"] and r["follow_up_on"] <= today and r["status"] != "closed"]
    return {"simulated": True, "funnel": reached, "follow_ups_due": due, "people": rows}


@router.post("/outreach/{person_id}/status")
def change_status(person_id: int, body: StatusIn, conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    if not conn.execute("SELECT 1 FROM people WHERE id = ?", (person_id,)).fetchone():
        raise HTTPException(404, "No such person")
    with transaction(conn):
        row = conn.execute("SELECT status FROM outreach WHERE person_id = ?", (person_id,)).fetchone()
        current = row["status"] if row else None
        if body.to not in TRANSITIONS[current]:
            raise HTTPException(409, f"Can't move from {current or 'not contacted'} to {body.to}")
        conn.execute("INSERT INTO outreach(person_id, status, updated_at) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id, person_id) "
                     "DO UPDATE SET status = excluded.status, updated_at = excluded.updated_at",
                     (person_id, body.to, now()))
        log_event(conn, person_id, "status", body.to)
        follow_up = None
        if body.to == "sent":
            # A first email usually needs one polite nudge; remind after FOLLOW_UP_DAYS unless a date is already set.
            existing = conn.execute("SELECT follow_up_on FROM outreach WHERE person_id = ?", (person_id,)).fetchone()
            follow_up = existing["follow_up_on"] if existing and existing["follow_up_on"] else None
            if not follow_up:
                follow_up = (date.today() + timedelta(days=FOLLOW_UP_DAYS)).isoformat()
                conn.execute("UPDATE outreach SET follow_up_on = ? WHERE person_id = ?", (follow_up, person_id))
                log_event(conn, person_id, "follow_up", follow_up)
        elif body.to in ("replied", "closed"):
            # They answered (or it's over): a "send a nudge" reminder would now be wrong.
            if conn.execute("UPDATE outreach SET follow_up_on = NULL WHERE person_id = ? AND follow_up_on IS NOT NULL",
                            (person_id,)).rowcount:
                log_event(conn, person_id, "follow_up", "cleared")
    return {"person_id": person_id, "status": body.to,
            "allowed_next": sorted(TRANSITIONS[body.to], key=PIPELINE_ORDER.index), "follow_up_on": follow_up}


def nudge_text(first: str, subject: str, sent_on: str | None) -> dict:
    """A short follow-up in the same thread. Deterministic and fact-free on purpose: everything worth saying was in
    the first email, and a nudge that adds new claims is one more thing that can be wrong."""
    sent = datetime.fromisoformat(sent_on) if sent_on else None
    when = f" from {sent.day} {sent:%b}" if sent else ""
    re_subject = subject if subject.lower().startswith("re:") else f"Re: {subject}"
    body = "\n\n".join([
        f"Hi {first},",
        f"Bumping my note{when} in case it got buried. Happy to keep it to a 15-minute call, or to send a short "
        "written answer to anything you'd want to know first.",
        "If the timing's wrong, no reply needed, and thanks for reading."])
    return {"subject": re_subject, "body": body}


@router.get("/outreach/{person_id}/nudge")
def nudge(person_id: int, conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    """Draft the follow-up for a founder who was emailed but hasn't replied."""
    row = conn.execute(
        "SELECT p.name, d.subject, o.status FROM people p JOIN outreach o ON o.person_id = p.id "
        "JOIN drafts d ON d.person_id = p.id WHERE p.id = ? ORDER BY d.id DESC LIMIT 1", (person_id,)).fetchone()
    if not row:
        raise HTTPException(404, "No draft for this founder")
    if row["status"] != "sent":
        raise HTTPException(409, "Nudges are for founders who were emailed and haven't replied")
    sent = conn.execute("SELECT at FROM events WHERE person_id = ? AND kind = 'status' AND detail = 'sent' "
                        "ORDER BY id DESC LIMIT 1", (person_id,)).fetchone()
    return nudge_text(_first_name(row["name"]), row["subject"], sent["at"] if sent else None)


@router.patch("/outreach/{person_id}")
def edit_outreach(person_id: int, body: OutreachEdit, conn: sqlite3.Connection = Depends(get_conn)) -> dict:  # noqa: B008
    with transaction(conn):
        if not conn.execute("SELECT 1 FROM outreach WHERE person_id = ?", (person_id,)).fetchone():
            raise HTTPException(404, "Start a draft for this person first")
        fields = body.model_dump(exclude_unset=True)
        if "notes" in fields:
            conn.execute("UPDATE outreach SET notes = ?, updated_at = ? WHERE person_id = ?",
                         (fields["notes"] or "", now(), person_id))
            log_event(conn, person_id, "note")
        if "follow_up_on" in fields:
            fu = fields["follow_up_on"].isoformat() if fields["follow_up_on"] else None
            conn.execute("UPDATE outreach SET follow_up_on = ?, updated_at = ? WHERE person_id = ?",
                         (fu, now(), person_id))
            log_event(conn, person_id, "follow_up", fu or "cleared")
    return dict(conn.execute("SELECT * FROM outreach WHERE person_id = ?", (person_id,)).fetchone())


@router.get("/events")
def events(person_id: int, conn: sqlite3.Connection = Depends(get_conn)) -> list[dict]:  # noqa: B008
    return [dict(r) for r in conn.execute("SELECT kind, detail, at FROM events WHERE person_id = ? ORDER BY id",
                                          (person_id,))]


@router.get("/transitions")
def transitions() -> dict:
    return {k or "none": sorted(v, key=PIPELINE_ORDER.index) for k, v in TRANSITIONS.items()}

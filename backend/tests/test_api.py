import dataclasses
import json
import os
import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.config import load_settings
from app.db import connect, init_db
from app.main import create_app
from tests.fixtures.make_cvs import build_all
from tests.fixtures.personas import BACKEND, GENERALIST, STUDENT, payload

TEST_INBOX = "me@example.com"
USER_TABLES = "profile, profile_facts, drafts, deliveries, outreach, events, settings, ai_calls"


def _postgres_test_db() -> str | None:
    """With TEST_DATABASE_URL set, the API tests run against Postgres in a separate `overlap_test` schema:
    seeded once by the first app start, with the user's tables emptied before every test."""
    url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not url:
        return None
    admin = connect(url)
    try:
        admin.execute("CREATE SCHEMA IF NOT EXISTS overlap_test")
    finally:
        admin.close()
    url += ("&" if "?" in url else "?") + "schema=overlap_test"
    conn = connect(url)
    try:
        init_db(conn)
        conn.execute(f"TRUNCATE {USER_TABLES} RESTART IDENTITY")
        if not conn.execute("SELECT 1 FROM companies LIMIT 1").fetchone():
            _copy_shared_from_public(conn)
    finally:
        conn.close()
    return url


SHARED_TABLES = ("sources", "companies", "people", "facts", "fact_sources", "email_findings", "email_summaries")


def _copy_shared_from_public(conn):
    """Seeding row by row over a long-distance link takes many minutes; copying the already-seeded public
    tables inside the database takes seconds. If public is empty, the app's own first-start seed runs instead."""
    if not conn.execute("SELECT 1 FROM public.companies LIMIT 1").fetchone():
        return
    conn.execute("BEGIN")
    for table in SHARED_TABLES:
        conn.execute(f"INSERT INTO overlap_test.{table} SELECT * FROM public.{table}")  # noqa: S608
        if table not in ("fact_sources", "email_summaries"):
            conn.execute(f"SELECT setval(pg_get_serial_sequence('overlap_test.{table}', 'id'), "
                         f"(SELECT COALESCE(MAX(id), 1) FROM overlap_test.{table}))")
    conn.execute("COMMIT")


def make_client(tmp_path, **overrides):
    db = overrides.pop("db_path", None) or _postgres_test_db() or tmp_path / "t.db"
    base = {"db_path": db, "mail_transport": "capture", "test_inbox": TEST_INBOX, "llm_provider": "none",
            "auth_mode": "none"}
    settings = dataclasses.replace(load_settings(), **{**base, **overrides})
    return TestClient(create_app(settings))


@pytest.fixture
def client(tmp_path):
    with make_client(tmp_path) as c:
        yield c


def person_id(client, slug_name):
    people = client.get("/api/people").json()["people"]
    return next(p["id"] for p in people if p["name"] == slug_name)


def test_fresh_database_seeds_from_snapshot(client):
    cov = client.get("/api/data/coverage").json()
    assert cov["companies"] >= 10 and cov["founders"] >= 20
    assert client.get("/api/health").json()["transport"] == "capture"


def test_ranking_works_with_no_profile(client):
    people = client.get("/api/people").json()["people"]
    assert len(people) >= 20
    assert all(p["shared_background"] == 0 for p in people)


def test_full_flow(client, tmp_path):
    cvs = build_all(tmp_path / "cvs")
    with cvs["single_column"].open("rb") as fh:
        proposal = client.post("/api/profile/cv", files={"file": ("cv.pdf", fh, "application/pdf")}).json()
    assert any(f["kind"] == "employer" and f["value"] == "Razorpay" for f in proposal["facts"])

    saved = client.put("/api/profile", json={**payload(STUDENT), "facts": STUDENT["facts"]}).json()
    assert any(f["kind"] == "city" and f["origin"] == "answer" for f in saved["facts"])

    people = client.get("/api/people").json()["people"]
    assert people[0]["career_fit"] > 0
    top = people[0]
    dossier = client.get(f"/api/people/{top['id']}").json()
    assert dossier["angles"], "the top-ranked founder should have at least one supported angle"
    # Redacted discovery summaries ship with the snapshot; a full address never reaches the API.
    assert dossier["email"]["label"] in {"not_researched", "published", "pattern_supported", "domain_ok",
                                         "no_mail_routing", "unknown"}
    assert "•••" in (dossier["email"]["redacted"] or "•••")

    draft = client.post("/api/drafts", json={"person_id": top["id"]}).json()
    assert draft["status"] == "drafted" and draft["facts_used"]
    assert len(draft["body"].split()) <= 120

    edited = client.patch(f"/api/drafts/{draft['id']}", json={"subject": "Hello", "body": "My own words"}).json()
    assert edited["edited"]
    # Regenerating over edits needs explicit confirmation.
    assert client.post(f"/api/drafts/{draft['id']}/regenerate", json={}).status_code == 409
    assert client.post("/api/drafts", json={"person_id": top["id"]}).status_code == 409

    key = str(uuid.uuid4())
    sent = client.post(f"/api/drafts/{draft['id']}/test-send",
                       json={"idempotency_key": key, "to": "founder@realcompany.com"}).json()
    assert sent["status"] == "captured" and sent["delivered_to"] == TEST_INBOX
    assert "founder@realcompany.com" not in sent["raw_message"]
    assert "To: " + TEST_INBOX in sent["raw_message"]
    again = client.post(f"/api/drafts/{draft['id']}/test-send", json={"idempotency_key": key}).json()
    assert again["duplicate"] and again["id"] == sent["id"]
    assert len(client.get("/api/outbox").json()) == 1

    # A test delivery is not outreach: status stays "drafted" until the user moves it.
    assert client.get(f"/api/drafts/{draft['id']}").json()["status"] == "drafted"
    eml = client.get(f"/api/drafts/{draft['id']}/eml")
    assert eml.headers["content-type"].startswith("message/rfc822")
    assert f"To: {TEST_INBOX}" in eml.text

    pid = top["id"]
    assert client.post(f"/api/outreach/{pid}/status", json={"to": "call_booked"}).status_code == 409
    sent_status = client.post(f"/api/outreach/{pid}/status", json={"to": "sent"}).json()
    assert sent_status["follow_up_on"] > date.today().isoformat()  # "sent" sets a nudge reminder
    nudge = client.get(f"/api/outreach/{pid}/nudge").json()
    current = client.get(f"/api/drafts/{draft['id']}").json()["subject"]
    assert nudge["subject"] == "Re: " + current and nudge["body"].startswith("Hi ")
    assert "Bumping my note from" in nudge["body"]
    assert client.post(f"/api/outreach/{pid}/status", json={"to": "replied"}).status_code == 200
    assert client.get(f"/api/outreach/{pid}/nudge").status_code == 409  # no nudging someone who replied
    assert client.get("/api/outreach").json()["people"][0]["follow_up_on"] is None  # a reply clears it
    assert client.post(f"/api/outreach/{pid}/status", json={"to": "call_booked"}).status_code == 200
    client.patch(f"/api/outreach/{pid}", json={"notes": "Call on Tuesday", "follow_up_on": "2026-12-01"})
    pipeline = client.get("/api/outreach").json()
    assert pipeline["funnel"] == {"drafted": 1, "sent": 1, "replied": 1, "call_booked": 1}
    assert pipeline["follow_ups_due"][0]["person_id"] == pid
    kinds = [e["kind"] for e in client.get(f"/api/events?person_id={pid}").json()]
    assert {"draft_created", "draft_edited", "test_delivery", "status", "note"} <= set(kinds)


def test_state_survives_restart(tmp_path):
    db = _postgres_test_db() or tmp_path / "t.db"
    with make_client(tmp_path, db_path=db) as c:
        c.put("/api/profile", json={**payload(BACKEND), "facts": BACKEND["facts"]})
        pid = c.get("/api/people").json()["people"][0]["id"]
        c.post("/api/drafts", json={"person_id": pid})
    with make_client(tmp_path, db_path=db) as c:
        assert c.get("/api/profile").json()["name"] == "Arjun Shetty"
        assert len(c.get("/api/drafts").json()) == 1


def test_reset_profile_removes_everything_personal(client):
    client.put("/api/profile", json={**payload(STUDENT), "facts": STUDENT["facts"]})
    pid = client.get("/api/people").json()["people"][0]["id"]
    d = client.post("/api/drafts", json={"person_id": pid}).json()
    client.post(f"/api/drafts/{d['id']}/test-send", json={"idempotency_key": "k" * 10})
    client.delete("/api/profile")
    assert client.get("/api/profile").json()["exists"] is False
    assert client.get("/api/drafts").json() == []
    assert client.get("/api/outbox").json() == []
    assert client.get("/api/outreach").json()["people"] == []
    assert client.get(f"/api/events?person_id={pid}").json() == []


def test_bulk_drafts_never_overwrite(client):
    client.put("/api/profile", json={**payload(GENERALIST), "facts": GENERALIST["facts"]})
    ids = [p["id"] for p in client.get("/api/people").json()["people"][:3]]
    first = client.post("/api/drafts", json={"person_id": ids[0]}).json()
    client.patch(f"/api/drafts/{first['id']}", json={"subject": "mine", "body": "mine"})
    result = client.post("/api/drafts/bulk", json={"person_ids": ids}).json()
    assert ids[0] in result["skipped"] and len(result["created"]) == 2
    assert client.get(f"/api/drafts/{first['id']}").json()["body"] == "mine"


def test_smtp_failure_keeps_draft_and_records_failure(tmp_path):
    with make_client(tmp_path, mail_transport="smtp", smtp_user="", smtp_password="") as c:
        pid = c.get("/api/people").json()["people"][0]["id"]
        d = c.post("/api/drafts", json={"person_id": pid}).json()
        r = c.post(f"/api/drafts/{d['id']}/test-send", json={"idempotency_key": "smtp-fail-1"}).json()
        assert r["status"] == "failed" and "SMTP_USER" in r["error"]
        assert c.get(f"/api/drafts/{d['id']}").json()["body"] == d["body"]


def test_bad_uploads_are_4xx(client):
    assert client.post("/api/profile/cv", files={"file": ("x.pdf", b"not a pdf", "application/pdf")}).status_code == 400
    bad = client.put("/api/profile", json={"facts": [{"kind": "employer", "value": ""}]})
    assert bad.status_code == 422
    assert client.put("/api/profile", json={"answers": {"target_sectors": ["crypto"]}}).status_code == 422


def test_long_interest_from_a_cv_can_be_saved(client):
    long = "Meta PyTorch OpenEnv Hackathon × Scaler School of Technology 2026"  # 65 characters
    assert client.put("/api/profile", json={"answers": {"interests": [long]}}).status_code == 200
    too_long = client.put("/api/profile", json={"answers": {"interests": ["x" * 121]}})
    assert too_long.status_code == 422


def test_profile_text_paste(client):
    text = "Education\nIIT Bombay, B.Tech 2020 - 2024\nSkills\nPython, Kubernetes\n"
    r = client.post("/api/profile/text", json={"text": text}).json()
    assert ("education", "IIT Bombay") in {(f["kind"], f["value"]) for f in r["facts"]}
    assert r["message"].startswith("Found")  # a short paste isn't mistaken for a scanned PDF


def test_settings_alpha_changes_ranking_inputs(client):
    client.put("/api/settings", json={"alpha": 0.2})
    assert client.get("/api/people").json()["alpha"] == 0.2
    assert json.loads(json.dumps(client.get("/api/settings").json()))["alpha"] == 0.2


def test_browser_calls_allowed_only_from_listed_sites(tmp_path):
    sites = ("https://overlap.example.app", "http://127.0.0.1:5173")
    with make_client(tmp_path, cors_origins=sites) as c:
        for origin in sites:
            r = c.options("/api/people", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
            assert r.headers.get("access-control-allow-origin") == origin
        r = c.options("/api/people", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
        assert "access-control-allow-origin" not in r.headers


def test_people_rows_carry_connection_chips(client):
    from tests.fixtures.personas import STUDENT, payload

    client.put("/api/profile", json=payload(STUDENT))
    rows = client.get("/api/people").json()["people"]
    chips = [c for r in rows for c in r["connections"]]
    assert any(c["kind"] == "shared" and c["label"] == "IIT Madras" for c in chips)
    assert all(c["label"] and c["reason"] for c in chips)
    top = client.get(f"/api/people/{rows[0]['id']}").json()
    assert top["connections"] == rows[0]["connections"]


def test_deployed_database_picks_up_new_email_summaries_and_names(tmp_path):
    """A deployed DB is seeded once; a redeploy with a new discovery run must still show the new evidence."""
    from app.main import refresh_shared_data
    from pipeline.build import DATA

    db = tmp_path / "deployed.db"
    with make_client(tmp_path, db_path=db):
        pass  # first start seeds everything
    conn = connect(db)
    slug = next(iter(json.loads((DATA / "email_summaries.json").read_text(encoding="utf-8"))))
    pid, name = conn.execute("SELECT id, name FROM people WHERE slug = ?", (slug,)).fetchone()
    conn.execute("UPDATE email_summaries SET best_label = 'unknown', summary = '{}' WHERE person_id = ?", (pid,))
    conn.execute("UPDATE people SET name = ? WHERE id = ?", (name.upper(), pid))
    conn.commit()
    companies = json.loads((DATA / "startups.json").read_text(encoding="utf-8"))["companies"]
    changed = refresh_shared_data(conn, companies)
    assert changed["names"] == 1 and changed["email_summaries"] > 0
    assert conn.execute("SELECT name FROM people WHERE id = ?", (pid,)).fetchone()[0] == name
    assert conn.execute("SELECT best_label FROM email_summaries WHERE person_id = ?", (pid,)).fetchone()[0] != "unknown"
    assert refresh_shared_data(conn, companies) == {"names": 0, "email_summaries": 0}  # nothing to do when in step

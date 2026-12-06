import dataclasses
import time
import uuid

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app import auth
from app.auth import Identity, recipient_for, verify
from app.config import load_settings
from app.main import create_app

URL = "https://proj.supabase.co"
KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())
USER_ID = str(uuid.uuid4())


def settings(tmp_path=None, **overrides):
    base = {"auth_mode": "supabase", "supabase_url": URL, "supabase_anon_key": "public-anon-key",
            "llm_provider": "none", "mail_transport": "smtp", "smtp_user": "u", "smtp_password": "p"}
    if tmp_path is not None:
        base["db_path"] = tmp_path / "t.db"
    return dataclasses.replace(load_settings(), **{**base, **overrides})


def token(key=KEY, **claims):
    body = {"sub": USER_ID, "aud": "authenticated", "iss": f"{URL}/auth/v1", "exp": int(time.time()) + 600,
            "role": "authenticated", "is_anonymous": False, **claims}
    return jwt.encode(body, key, algorithm="ES256", headers={"kid": "test"})


@pytest.fixture(autouse=True)
def project_key(monkeypatch):
    monkeypatch.setattr(auth, "signing_key", lambda s, t: KEY.public_key())


def test_valid_session_token_gives_the_user():
    who = verify(settings(), token())
    assert who == Identity(USER_ID, anonymous=False, token=who.token)


def test_anonymous_sessions_are_marked():
    assert verify(settings(), token(is_anonymous=True)).anonymous


@pytest.mark.parametrize("bad", [
    {"key": OTHER_KEY},
    {"exp": int(time.time()) - 10},
    {"aud": "anon"},
    {"iss": "https://evil.example/auth/v1"},
])
def test_forged_expired_or_foreign_tokens_are_refused(bad):
    key = bad.pop("key", KEY)
    with pytest.raises(jwt.PyJWTError):
        verify(settings(), token(key, **bad))


def test_api_needs_a_session_but_health_does_not(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/people").status_code == 401
        assert client.get("/api/people", headers={"Authorization": "Bearer nonsense"}).status_code == 401
        ok = client.get("/api/people", headers={"Authorization": f"Bearer {token()}"})
        assert ok.status_code == 200 and ok.json()["people"]


# ---------- who receives a test email ----------

def lookup(status=200, **user):
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(status, json={"id": USER_ID, "email": "me@gmail.com",
                                            "email_confirmed_at": "2026-12-05T10:00:00Z", **user})
    return httpx.MockTransport(handler), seen


def test_confirmed_sign_in_email_is_the_only_recipient():
    transport, seen = lookup()
    to, _ = recipient_for(settings(), Identity(USER_ID, False, "tok"), transport)
    assert to == "me@gmail.com"
    assert seen[0].url == f"{URL}/auth/v1/user" and seen[0].headers["authorization"] == "Bearer tok"


@pytest.mark.parametrize(("status", "user"), [
    (200, {"email_confirmed_at": None}),
    (200, {"email": None}),
    (200, {"id": "someone-else"}),
    (401, {}),
    (500, {}),
])
def test_unconfirmed_or_failed_lookups_never_deliver(status, user):
    transport, _ = lookup(status, **user)
    assert recipient_for(settings(), Identity(USER_ID, False, "tok"), transport)[0] is None


def test_demo_sessions_never_deliver_and_never_ask():
    transport, seen = lookup()
    assert recipient_for(settings(), Identity(USER_ID, True, "tok"), transport)[0] is None and not seen


def test_network_failure_keeps_the_email_in_the_outbox():
    def boom(request):
        raise httpx.ConnectError("down")
    assert recipient_for(settings(), Identity(USER_ID, False, "tok"), httpx.MockTransport(boom))[0] is None


def test_demo_session_test_send_is_captured_even_with_smtp_configured(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr("smtplib.SMTP_SSL", lambda *a, **k: sent.append(a))
    with TestClient(create_app(settings(tmp_path))) as client:
        h = {"Authorization": f"Bearer {token(is_anonymous=True)}"}
        pid = client.get("/api/people", headers=h).json()["people"][0]["id"]
        draft = client.post("/api/drafts", json={"person_id": pid}, headers=h).json()
        r = client.post(f"/api/drafts/{draft['id']}/test-send", json={"idempotency_key": str(uuid.uuid4())},
                        headers=h).json()
    assert r["transport"] == "capture" and r["status"] == "captured" and r["delivered_to"] == "outbox only"
    assert "demo" in r["recipient_note"] and not sent


def test_test_emails_stop_at_the_daily_allowance(tmp_path, monkeypatch):
    from app import outreach_api
    delivered = []
    monkeypatch.setattr(outreach_api, "recipient_for", lambda s, who: ("me@example.com", "your confirmed email"))
    monkeypatch.setattr(outreach_api, "deliver", lambda s, msg, t: delivered.append(t) or ("delivered", None))
    with TestClient(create_app(settings(tmp_path, send_user_daily_limit=2))) as client:
        h = {"Authorization": f"Bearer {token()}"}
        pid = client.get("/api/people", headers=h).json()["people"][0]["id"]
        draft = client.post("/api/drafts", json={"person_id": pid}, headers=h).json()
        sends = [client.post(f"/api/drafts/{draft['id']}/test-send", json={"idempotency_key": str(uuid.uuid4())},
                             headers=h).json() for _ in range(3)]
    assert [s["transport"] for s in sends] == ["smtp", "smtp", "capture"]
    assert sends[2]["delivered_to"] == "outbox only" and "2 test emails" in sends[2]["recipient_note"]
    assert delivered == ["smtp", "smtp", "capture"]


def test_ai_allowance_is_per_user_and_smaller_for_demos(tmp_path):
    from app.db import connect, init_db
    from app.llm import LLMUnavailable, for_user
    conn = connect(tmp_path / "ai.db")
    init_db(conn)
    s = settings(llm_provider="groq", llm_api_key="k", ai_user_daily_limit=3, ai_demo_daily_limit=1)
    for _ in range(3):
        conn.execute("INSERT INTO ai_calls(user_id, purpose, model, outcome, latency_ms, tokens, at) "
                     "VALUES ('someone-else', 'email', 'm', 'ok', 1, 1, ?)", (time.strftime("%Y-%m-%dT%H:%M:%S"),))
    me = for_user(s, conn, Identity(USER_ID, anonymous=False))
    assert me.user_limit == 3 and me.user_calls_today() == 0  # other people's calls don't count against me
    assert for_user(s, conn, Identity(USER_ID, anonymous=True)).user_limit == 1
    assert for_user(dataclasses.replace(s, auth_mode="none"), conn, Identity("local", False)).user_limit is None
    me._record("email", "ok", 1, 1)
    me._record("email", "ok", 1, 1)
    me._record("email", "ok", 1, 1)
    with pytest.raises(LLMUnavailable, match="allowance"):
        me.chat_json("email", [], {})


def test_delete_account_removes_every_personal_row(tmp_path):
    from app.db import connect
    from tests.fixtures.personas import STUDENT, payload
    with TestClient(create_app(settings(tmp_path))) as client:
        h = {"Authorization": f"Bearer {token()}"}
        client.put("/api/profile", json={**payload(STUDENT), "facts": STUDENT["facts"]}, headers=h)
        pid = client.get("/api/people", headers=h).json()["people"][0]["id"]
        d = client.post("/api/drafts", json={"person_id": pid}, headers=h).json()
        client.post(f"/api/drafts/{d['id']}/test-send", json={"idempotency_key": str(uuid.uuid4())}, headers=h)
        client.put("/api/settings", json={"alpha": 0.9}, headers=h)
        assert client.delete("/api/account", headers=h).json() == {"deleted": True}
        assert client.get("/api/profile", headers=h).json()["exists"] is False
    conn = connect(tmp_path / "t.db")
    for table in ("profile", "profile_facts", "drafts", "deliveries", "outreach", "events", "settings"):
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
    assert conn.execute("SELECT COUNT(*) FROM ai_calls WHERE user_id = ?", (USER_ID,)).fetchone()[0] == 0
    conn.close()


def test_the_local_app_has_no_account_to_delete(tmp_path):
    with TestClient(create_app(settings(tmp_path, auth_mode="none"))) as client:
        assert client.delete("/api/account").status_code == 400

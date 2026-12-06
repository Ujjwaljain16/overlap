"""Two signed-in users on Postgres can't see or change each other's data. Needs TEST_DATABASE_URL; skipped
otherwise. Runs through the real API, as the restricted database role the deployed app uses."""

import dataclasses
import os
import uuid

import pytest
from fastapi.testclient import TestClient

from app import auth
from app.config import load_settings
from app.db import connect
from app.main import create_app
from tests.fixtures.personas import STUDENT, payload
from tests.test_api import _postgres_test_db
from tests.test_auth import KEY, token

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="needs TEST_DATABASE_URL")

A, B = str(uuid.uuid4()), str(uuid.uuid4())


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(auth, "signing_key", lambda s, t: KEY.public_key())
    settings = dataclasses.replace(load_settings(), db_path=_postgres_test_db(), auth_mode="supabase",
                                   supabase_url="https://proj.supabase.co", supabase_anon_key="k",
                                   llm_provider="none", mail_transport="capture")
    with TestClient(create_app(settings)) as c:
        yield c


def as_user(uid):
    return {"Authorization": f"Bearer {token(sub=uid)}"}


def test_users_only_ever_see_their_own_rows(client):
    a, b = as_user(A), as_user(B)
    assert client.put("/api/profile", json=payload(STUDENT), headers=a).status_code == 200
    pid = client.get("/api/people", headers=a).json()["people"][0]["id"]
    draft = client.post("/api/drafts", json={"person_id": pid}, headers=a).json()
    assert client.post(f"/api/drafts/{draft['id']}/test-send", json={"idempotency_key": str(uuid.uuid4())},
                       headers=a).status_code == 200
    assert client.put("/api/settings", json={"alpha": 0.9}, headers=a).status_code == 200

    # B sees none of it, can't open or change A's draft by id, and keeps the default settings.
    assert client.get("/api/profile", headers=b).json()["exists"] is False
    assert client.get("/api/drafts", headers=b).json() == []
    assert client.get(f"/api/drafts/{draft['id']}", headers=b).status_code == 404
    assert client.patch(f"/api/drafts/{draft['id']}", json={"subject": "x", "body": "y"},
                        headers=b).status_code == 404
    assert client.get("/api/outbox", headers=b).json() == []
    assert client.get("/api/outreach", headers=b).json()["people"] == []
    assert client.get("/api/settings", headers=b).json()["alpha"] != 0.9

    # A still has everything; B's own draft for the same founder doesn't collide with A's.
    assert client.get("/api/profile", headers=a).json()["exists"] is True
    assert [d["id"] for d in client.get("/api/drafts", headers=a).json()] == [draft["id"]]
    b_draft = client.post("/api/drafts", json={"person_id": pid}, headers=b)
    assert b_draft.status_code == 200
    assert len(client.get("/api/drafts", headers=a).json()) == 1

    # Each row is stamped with its owner (read as the table owner, outside row-level security).
    conn = connect(client.app.state.settings.db_path)
    try:
        owner = {r[0]: r[1] for r in conn.execute("SELECT id, user_id FROM drafts WHERE id IN (?, ?)",
                                                  (draft["id"], b_draft.json()["id"]))}
    finally:
        conn.close()
    assert owner == {draft["id"]: A, b_draft.json()["id"]: B}


def test_deleting_an_account_leaves_other_users_untouched(client):
    a, b = as_user(A), as_user(B)
    for h in (a, b):
        assert client.put("/api/profile", json=payload(STUDENT), headers=h).status_code == 200
        pid = client.get("/api/people", headers=h).json()["people"][0]["id"]
        assert client.post("/api/drafts", json={"person_id": pid}, headers=h).status_code == 200
    assert client.delete("/api/account", headers=a).json() == {"deleted": True}
    assert client.get("/api/profile", headers=a).json()["exists"] is False
    assert client.get("/api/drafts", headers=a).json() == []
    assert client.get("/api/profile", headers=b).json()["exists"] is True
    assert len(client.get("/api/drafts", headers=b).json()) == 1

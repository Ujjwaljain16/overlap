from app.db import SCHEMA, Row, connect, init_db, is_postgres, translate

OLD_USER_TABLES = """
CREATE TABLE profile (id INTEGER PRIMARY KEY CHECK (id = 1), name TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '', cv_text TEXT NOT NULL DEFAULT '', answers TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL);
CREATE TABLE profile_facts (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, value TEXT NOT NULL, excerpt TEXT,
    section TEXT, origin TEXT NOT NULL, confirmed INTEGER NOT NULL DEFAULT 1);
CREATE TABLE drafts (id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL UNIQUE REFERENCES people(id),
    angle TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL, facts_used TEXT NOT NULL,
    generator TEXT NOT NULL, edited INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE deliveries (id INTEGER PRIMARY KEY, draft_id INTEGER NOT NULL REFERENCES drafts(id),
    idempotency_key TEXT NOT NULL UNIQUE, transport TEXT NOT NULL, delivered_to TEXT NOT NULL,
    intended_for TEXT NOT NULL, status TEXT NOT NULL, error TEXT, raw_message TEXT, at TEXT NOT NULL);
CREATE TABLE outreach (person_id INTEGER PRIMARY KEY REFERENCES people(id), status TEXT NOT NULL,
    follow_up_on TEXT, notes TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL);
CREATE TABLE events (id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL, kind TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '', at TEXT NOT NULL);
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE ai_calls (id INTEGER PRIMARY KEY, purpose TEXT NOT NULL, model TEXT NOT NULL, outcome TEXT NOT NULL,
    latency_ms INTEGER NOT NULL, tokens INTEGER, at TEXT NOT NULL);
CREATE INDEX ai_calls_at ON ai_calls(at);
"""


def test_single_user_database_moves_to_per_user_layout_keeping_every_row(tmp_path):
    conn = connect(tmp_path / "old.db")
    conn.executescript(SCHEMA.read_text(encoding="utf-8").split("-- ---------- per-user data")[0] + OLD_USER_TABLES)
    conn.executescript("""
        INSERT INTO companies(id, slug, name, website, domain, why_selected) VALUES (1, 'acme', 'Acme', 'w', 'd', 'x');
        INSERT INTO people(id, slug, company_id, name, role) VALUES (7, 'asha', 1, 'Asha', 'CTO');
        INSERT INTO profile(id, name, updated_at) VALUES (1, 'Kavya', 't');
        INSERT INTO profile_facts(id, kind, value, origin) VALUES (3, 'skill', 'Python', 'cv');
        INSERT INTO drafts(id, person_id, angle, subject, body, facts_used, generator, created_at, updated_at)
            VALUES (5, 7, '{}', 's', 'b', '[]', 'template', 't', 't');
        INSERT INTO deliveries(id, draft_id, idempotency_key, transport, delivered_to, intended_for, status, at)
            VALUES (9, 5, 'k1', 'capture', 'me@x', 'asha@acme', 'captured', 't');
        INSERT INTO outreach(person_id, status, updated_at) VALUES (7, 'sent', 't');
        INSERT INTO settings(key, value) VALUES ('alpha', '0.7');
    """)
    init_db(conn)
    assert conn.execute("SELECT user_id, name FROM profile").fetchone()[:] == ("local", "Kavya")
    assert conn.execute("SELECT id, user_id FROM drafts").fetchone()[:] == (5, "local")
    assert conn.execute("SELECT draft_id, user_id FROM deliveries").fetchone()[:] == (5, "local")
    assert conn.execute("SELECT user_id, status FROM outreach WHERE person_id = 7").fetchone()[:] == ("local", "sent")
    assert conn.execute("SELECT value FROM settings WHERE user_id = 'local' AND key = 'alpha'").fetchone()[0] == "0.7"
    assert conn.execute("SELECT COUNT(*) FROM profile_facts WHERE user_id = 'local'").fetchone()[0] == 1
    assert not conn.execute("SELECT name FROM sqlite_master WHERE name LIKE '%_v1'").fetchall()
    assert "drafts(id)" in conn.execute("SELECT sql FROM sqlite_master WHERE name = 'deliveries'").fetchone()[0]
    init_db(conn)  # idempotent


def test_placeholders_become_postgres_style_outside_strings():
    assert translate("SELECT * FROM t WHERE a=? AND b='?'") == "SELECT * FROM t WHERE a=%s AND b='?'"


def test_literal_percent_is_escaped():
    assert translate("SELECT * FROM t WHERE a LIKE '%x%' AND b=?") == "SELECT * FROM t WHERE a LIKE '%%x%%' AND b=%s"


def test_insert_into_id_tables_returns_the_new_id():
    assert translate("INSERT INTO drafts(a) VALUES (?)") == "INSERT INTO drafts(a) VALUES (%s) RETURNING id"
    assert translate("INSERT INTO outreach(a) VALUES (?)") == "INSERT INTO outreach(a) VALUES (%s)"


def test_insert_or_ignore_becomes_on_conflict_do_nothing():
    assert translate("INSERT OR IGNORE INTO fact_sources(a, b) VALUES (?,?)") == \
        "INSERT INTO fact_sources(a, b) VALUES (%s,%s) ON CONFLICT DO NOTHING"


def test_row_reads_by_index_and_name_and_converts_to_dict():
    row = Row((1, "Acme"), ("id", "name"))
    assert row[0] == 1 and row["name"] == "Acme"
    assert dict(row) == {"id": 1, "name": "Acme"}


def test_backend_is_picked_from_the_target():
    assert is_postgres("postgresql://u@h/db") and not is_postgres("data/overlap.db")


def test_old_databases_accept_brevo_deliveries(tmp_path):
    """Before Brevo, deliveries had CHECK (transport IN ('capture', 'smtp')): init_db must widen it, keeping rows."""
    from app.db import SCHEMA, connect, init_db

    path = tmp_path / "old.db"
    conn = connect(path)
    old_schema = SCHEMA.read_text(encoding="utf-8").replace("('capture', 'smtp', 'brevo')", "('capture', 'smtp')")
    conn.executescript(old_schema)
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("INSERT INTO deliveries(draft_id, idempotency_key, transport, delivered_to, intended_for, status, at) "
                 "VALUES (1, 'k1', 'capture', 'me@x.test', 'F, Co', 'captured', 'now')")
    conn.commit()
    init_db(conn)
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("INSERT INTO deliveries(draft_id, idempotency_key, transport, delivered_to, intended_for, status, at) "
                 "VALUES (1, 'k2', 'brevo', 'me@x.test', 'F, Co', 'delivered', 'now')")
    assert [r[0] for r in conn.execute("SELECT transport FROM deliveries ORDER BY id")] == ["capture", "brevo"]
    init_db(conn)  # idempotent
    assert conn.execute("SELECT COUNT(*) FROM deliveries").fetchone()[0] == 2

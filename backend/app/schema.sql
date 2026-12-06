PRAGMA foreign_keys = ON;

-- ---------- startup database (seeded from data/startups.json) ----------

CREATE TABLE IF NOT EXISTS sources (
    id            INTEGER PRIMARY KEY,
    url           TEXT NOT NULL UNIQUE,
    kind          TEXT NOT NULL CHECK (kind IN ('official_site', 'founder_bio', 'eng_blog', 'careers',
                                               'wikipedia', 'wikidata', 'interview', 'press', 'directory')),
    title         TEXT,
    retrieved_at  TEXT NOT NULL,
    published_at  TEXT
);

CREATE TABLE IF NOT EXISTS companies (
    id            INTEGER PRIMARY KEY,
    slug          TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    website       TEXT NOT NULL,
    domain        TEXT NOT NULL,
    why_selected  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS people (
    id            INTEGER PRIMARY KEY,
    slug          TEXT NOT NULL UNIQUE,
    company_id    INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    name          TEXT NOT NULL,
    role          TEXT NOT NULL
);

-- Every fact about a company or person is a row; absence means unknown.
CREATE TABLE IF NOT EXISTS facts (
    id            INTEGER PRIMARY KEY,
    subject_type  TEXT NOT NULL CHECK (subject_type IN ('company', 'person')),
    subject_id    INTEGER NOT NULL,
    kind          TEXT NOT NULL,
    value         TEXT NOT NULL,
    detail        TEXT
);
CREATE INDEX IF NOT EXISTS facts_subject ON facts(subject_type, subject_id);

CREATE TABLE IF NOT EXISTS fact_sources (
    fact_id       INTEGER NOT NULL REFERENCES facts(id) ON DELETE CASCADE,
    source_id     INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    PRIMARY KEY (fact_id, source_id)
);

-- Email evidence kept as separate dimensions; the UI label is derived from them.
CREATE TABLE IF NOT EXISTS email_findings (
    id            INTEGER PRIMARY KEY,
    person_id     INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    address       TEXT NOT NULL,
    published     TEXT NOT NULL DEFAULT 'no'      CHECK (published IN ('yes', 'no')),
    pattern       TEXT NOT NULL DEFAULT 'guess'   CHECK (pattern IN ('published', 'supported', 'guess')),
    domain_mx     TEXT NOT NULL DEFAULT 'unknown' CHECK (domain_mx IN ('ok', 'none', 'unknown')),
    mailbox       TEXT NOT NULL DEFAULT 'not_checked'
                  CHECK (mailbox IN ('accepted', 'rejected', 'catch_all', 'inconclusive', 'not_checked')),
    rank          INTEGER NOT NULL DEFAULT 0,
    evidence      TEXT NOT NULL DEFAULT '{}',
    checked_at    TEXT NOT NULL,
    UNIQUE (person_id, address)
);

-- Committed, redacted summary per founder so a fresh clone shows discovery results without addresses.
CREATE TABLE IF NOT EXISTS email_summaries (
    person_id     INTEGER PRIMARY KEY REFERENCES people(id) ON DELETE CASCADE,
    best_label    TEXT NOT NULL,
    redacted      TEXT,
    summary       TEXT NOT NULL DEFAULT '{}'
);


-- ---------- per-user data ----------
-- Every row belongs to a user. Locally there is one user, 'local'; hosted, Postgres fills user_id from the
-- signed-in user and row-level security hides everyone else's rows (see schema_pg.sql).

CREATE TABLE IF NOT EXISTS profile (
    user_id       TEXT NOT NULL DEFAULT 'local' PRIMARY KEY,
    id            INTEGER NOT NULL DEFAULT 1 CHECK (id = 1),
    name          TEXT NOT NULL DEFAULT '',
    email         TEXT NOT NULL DEFAULT '',
    cv_text       TEXT NOT NULL DEFAULT '',
    answers       TEXT NOT NULL DEFAULT '{}',
    updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profile_facts (
    id            INTEGER PRIMARY KEY,
    user_id       TEXT NOT NULL DEFAULT 'local',
    kind          TEXT NOT NULL,
    value         TEXT NOT NULL,
    excerpt       TEXT,
    section       TEXT,
    origin        TEXT NOT NULL CHECK (origin IN ('cv', 'answer', 'manual')),
    confirmed     INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS profile_facts_user ON profile_facts(user_id);

-- ---------- outreach ----------

CREATE TABLE IF NOT EXISTS drafts (
    id            INTEGER PRIMARY KEY,
    user_id       TEXT NOT NULL DEFAULT 'local',
    person_id     INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    angle         TEXT NOT NULL,
    subject       TEXT NOT NULL,
    body          TEXT NOT NULL,
    facts_used    TEXT NOT NULL,
    generator     TEXT NOT NULL,
    edited        INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,
    UNIQUE (user_id, person_id)
);

CREATE TABLE IF NOT EXISTS deliveries (
    id              INTEGER PRIMARY KEY,
    user_id         TEXT NOT NULL DEFAULT 'local',
    draft_id        INTEGER NOT NULL REFERENCES drafts(id) ON DELETE CASCADE,
    idempotency_key TEXT NOT NULL UNIQUE,
    transport       TEXT NOT NULL CHECK (transport IN ('capture', 'smtp', 'brevo')),
    delivered_to    TEXT NOT NULL,
    intended_for    TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('pending', 'captured', 'delivered', 'failed', 'unknown')),
    error           TEXT,
    raw_message     TEXT,
    at              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS outreach (
    user_id       TEXT NOT NULL DEFAULT 'local',
    person_id     INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    status        TEXT NOT NULL CHECK (status IN ('drafted', 'sent', 'replied', 'call_booked', 'closed',
                                                  'no_reply')),
    follow_up_on  TEXT,
    notes         TEXT NOT NULL DEFAULT '',
    updated_at    TEXT NOT NULL,
    PRIMARY KEY (user_id, person_id)
);

CREATE TABLE IF NOT EXISTS events (
    id            INTEGER PRIMARY KEY,
    user_id       TEXT NOT NULL DEFAULT 'local',
    person_id     INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    kind          TEXT NOT NULL,
    detail        TEXT NOT NULL DEFAULT '',
    at            TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS events_user ON events(user_id, person_id);

CREATE TABLE IF NOT EXISTS settings (
    user_id       TEXT NOT NULL DEFAULT 'local',
    key           TEXT NOT NULL,
    value         TEXT NOT NULL,
    PRIMARY KEY (user_id, key)
);

-- ---------- AI usage (no prompt or output text is stored) ----------

CREATE TABLE IF NOT EXISTS ai_calls (
    id          INTEGER PRIMARY KEY,
    user_id     TEXT DEFAULT 'local',
    purpose     TEXT NOT NULL,
    model       TEXT NOT NULL,
    outcome     TEXT NOT NULL,
    latency_ms  INTEGER NOT NULL,
    tokens      INTEGER,
    at          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ai_calls_at ON ai_calls(at);

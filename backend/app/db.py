"""Database access: SQLite locally, Postgres (Supabase) when hosted, behind one small connection interface.

The app's SQL is written once, in SQLite's dialect with `?` placeholders. `PgConnection` translates the few
differences (placeholders, INSERT OR IGNORE, lastrowid, BEGIN IMMEDIATE) so every query runs on both.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Generator, Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

SCHEMA = Path(__file__).resolve().parent / "schema.sql"
SCHEMA_PG = Path(__file__).resolve().parent / "schema_pg.sql"

# Tables with an `id` column, so an INSERT can report the new row's id like sqlite3's lastrowid.
ID_TABLES = {"sources", "companies", "people", "facts", "email_findings", "profile", "profile_facts", "drafts",
             "deliveries", "events", "ai_calls"}
LOCAL_USER = "local"  # the only user of a local SQLite install, and of a Postgres one without sign-in
INSERT_INTO = re.compile(r"^\s*INSERT\s+(?:OR\s+IGNORE\s+)?INTO\s+(\w+)", re.I)


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def is_postgres(target: Path | str) -> bool:
    return str(target).startswith(("postgres://", "postgresql://"))


def split_schema(url: str) -> tuple[str, str]:
    """A Postgres URL may carry `schema=<name>` (our own option): Supabase's pooler ignores the standard
    search_path startup option, so the schema is set after connecting instead."""
    parts = urlsplit(url)
    query = parse_qsl(parts.query, keep_blank_values=True)
    schema = next((v for k, v in query if k == "schema"), "public")
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", schema):
        raise ValueError("schema must be a plain lowercase identifier")
    rest = urlencode([(k, v) for k, v in query if k != "schema"])
    return urlunsplit(parts._replace(query=rest)), schema


def connect(target: Path | str) -> Any:
    """A SQLite path or a Postgres URL. Both return an object with execute() like sqlite3's."""
    if is_postgres(target):
        import psycopg

        url, schema = split_schema(str(target))
        raw = psycopg.connect(url, autocommit=True, connect_timeout=15)
        raw.execute(f"SET search_path TO {schema}")
        return PgConnection(raw)
    conn = sqlite3.connect(str(target), isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    if str(target) != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(conn: Any) -> None:
    if isinstance(conn, PgConnection):
        conn.raw.execute(SCHEMA_PG.read_text(encoding="utf-8"))
        return
    old_layout = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='profile'").fetchone() and \
        "user_id" not in {r[1] for r in conn.execute("PRAGMA table_info(profile)")}
    if old_layout:
        _migrate_to_per_user(conn)
    else:
        conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    _widen_transport_check(conn)


DELIVERY_COLUMNS = ("id, user_id, draft_id, idempotency_key, transport, delivered_to, intended_for, status, error, "
                    "raw_message, at")


def _widen_transport_check(conn: sqlite3.Connection) -> None:
    """Databases created before the Brevo transport have CHECK (transport IN ('capture', 'smtp')), which would
    make every Brevo test send fail. SQLite can't alter a CHECK, so rebuild the table, keeping every row."""
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='deliveries'").fetchone()
    if not row or "'brevo'" in row[0]:
        return
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        with conn:
            conn.execute("ALTER TABLE deliveries RENAME TO deliveries_before_brevo")
            create = re.search(r"CREATE TABLE IF NOT EXISTS deliveries \(.*?\n\);", SCHEMA.read_text(encoding="utf-8"),
                               re.S)
            conn.execute(create.group(0))
            copy = f"INSERT INTO deliveries ({DELIVERY_COLUMNS}) SELECT {DELIVERY_COLUMNS} FROM deliveries_before_brevo"  # noqa: S608, E501 (fixed names)
            conn.execute(copy)
            conn.execute("DROP TABLE deliveries_before_brevo")
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


# Columns copied when a single-user database is moved to the per-user layout (every row becomes 'local').
PER_USER_COLUMNS = {
    "profile": "id, name, email, cv_text, answers, updated_at",
    "profile_facts": "id, kind, value, excerpt, section, origin, confirmed",
    "drafts": "id, person_id, angle, subject, body, facts_used, generator, edited, created_at, updated_at",
    "deliveries": "id, draft_id, idempotency_key, transport, delivered_to, intended_for, status, error, "
                  "raw_message, at",
    "outreach": "person_id, status, follow_up_on, notes, updated_at",
    "events": "id, person_id, kind, detail, at",
    "settings": "key, value",
    "ai_calls": "id, purpose, model, outcome, latency_ms, tokens, at",
}


def _migrate_to_per_user(conn: sqlite3.Connection) -> None:
    """Recreate the user's tables with a user_id column, keeping every row and id (SQLite can't alter keys)."""
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("PRAGMA legacy_alter_table = ON")  # keep other tables' references pointing at the new tables
    try:
        conn.execute("BEGIN IMMEDIATE")
        for table in PER_USER_COLUMNS:
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                conn.execute(f"ALTER TABLE {table} RENAME TO {table}_v1")
        for name in ("ai_calls_at",):
            conn.execute(f"DROP INDEX IF EXISTS {name}")
        buf = ""
        for line in SCHEMA.read_text(encoding="utf-8").splitlines():
            if line.lstrip().startswith("--"):
                continue
            buf += line + "\n"
            if sqlite3.complete_statement(buf):
                conn.execute(buf)
                buf = ""
        for table, cols in PER_USER_COLUMNS.items():
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (f"{table}_v1",)).fetchone():
                conn.execute(f"INSERT INTO {table}(user_id, {cols}) SELECT 'local', {cols} FROM {table}_v1")  # noqa: S608 (fixed names)
                conn.execute(f"DROP TABLE {table}_v1")
        if conn.execute("PRAGMA foreign_key_check").fetchall():
            raise RuntimeError("per-user migration left broken references")
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.execute("PRAGMA legacy_alter_table = OFF")
        conn.execute("PRAGMA foreign_keys = ON")


@contextmanager
def transaction(conn: Any) -> Generator[Any]:
    """BEGIN IMMEDIATE (SQLite) so concurrent writers queue instead of failing half-way; plain BEGIN on Postgres."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


@contextmanager
def open_db(target: Path | str, user_id: str = LOCAL_USER) -> Generator[Any]:
    """A connection for one request by one user.

    SQLite: a file connection; there is only the local user. Postgres: borrowed from a pool (a new TLS
    connection to the hosted database takes about a second) and switched to the restricted overlap_app role
    with the user's id set, so row-level security only shows and accepts that user's rows."""
    if not is_postgres(target):
        conn = connect(target)
        try:
            yield conn
        finally:
            conn.close()
        return
    with _pool(str(target)).connection() as raw:
        raw.execute("SET ROLE overlap_app")
        raw.execute("SELECT set_config('app.user_id', %s, false)", (user_id,))
        try:
            yield PgConnection(raw)
        finally:
            raw.execute("RESET ROLE")
            raw.execute("RESET app.user_id")


_pools: dict[str, Any] = {}


def _pool(target: str) -> Any:
    if target not in _pools:
        from psycopg_pool import ConnectionPool

        url, schema = split_schema(target)

        def configure(raw: Any) -> None:
            raw.execute(f"SET search_path TO {schema}")

        def reset(raw: Any) -> None:
            # the pool has already rolled back any open transaction; never hand out a connection in a user's role
            raw.execute("RESET ROLE")
            raw.execute("RESET app.user_id")

        _pools[target] = ConnectionPool(url, min_size=1, max_size=5, open=True, timeout=15,
                                        configure=configure, reset=reset,
                                        kwargs={"autocommit": True, "connect_timeout": 15})
    return _pools[target]


# ---------- Postgres ----------

class Row(tuple):
    """Readable by index or by column name, and convertible with dict(), like sqlite3.Row."""

    _names: tuple[str, ...] = ()

    def __new__(cls, values: Sequence, names: tuple[str, ...]) -> Row:
        row = super().__new__(cls, values)
        row._names = names
        return row

    def __getitem__(self, key: Any) -> Any:  # type: ignore[override]
        if isinstance(key, str):
            return super().__getitem__(self._names.index(key))
        return super().__getitem__(key)

    def keys(self) -> list[str]:
        return list(self._names)


def _row_factory(cursor: Any) -> Any:
    names = tuple(d.name for d in cursor.description) if cursor.description else ()
    return lambda values: Row(values, names)


def translate(sql: str) -> str:
    """SQLite dialect to Postgres: `?` to `%s` outside string literals, literal % escaped, INSERT OR IGNORE."""
    out, in_str = [], False
    for ch in sql:
        if ch == "'":
            in_str = not in_str
            out.append(ch)
        elif ch == "?" and not in_str:
            out.append("%s")
        elif ch == "%":
            out.append("%%")
        else:
            out.append(ch)
    sql = "".join(out)
    if re.match(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO", sql, re.I):
        sql = re.sub(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO", "INSERT INTO", sql, flags=re.I) + " ON CONFLICT DO NOTHING"
    m = INSERT_INTO.match(sql)
    if m and m.group(1).lower() in ID_TABLES and not re.search(r"\bRETURNING\b", sql, re.I):
        sql += " RETURNING id"
    return sql


class PgCursor:
    def __init__(self, cursor: Any, returning_id: bool) -> None:
        self._cur = cursor
        self._buffer: list | None = None
        self.lastrowid = None
        if returning_id and cursor.description:
            self._buffer = cursor.fetchall()
            if self._buffer:
                self.lastrowid = self._buffer[0][0]

    @property
    def rowcount(self) -> int:
        return self._cur.rowcount

    def fetchone(self) -> Row | None:
        if self._buffer is not None:
            return self._buffer.pop(0) if self._buffer else None
        return self._cur.fetchone() if self._cur.description else None

    def fetchall(self) -> list[Row]:
        if self._buffer is not None:
            rows, self._buffer = self._buffer, []
            return rows
        return self._cur.fetchall() if self._cur.description else []

    def __iter__(self) -> Iterator[Row]:
        return iter(self.fetchall())


class PgConnection:
    """Wraps a psycopg connection (autocommit; transaction() issues BEGIN/COMMIT itself)."""

    def __init__(self, raw: Any) -> None:
        self.raw = raw
        self.raw.row_factory = _row_factory

    def execute(self, sql: str, params: Sequence = ()) -> PgCursor:
        if re.fullmatch(r"\s*BEGIN\s+IMMEDIATE\s*", sql, re.I):
            sql = "BEGIN"
        pg_sql = translate(sql)
        returning_id = pg_sql.rstrip().endswith("RETURNING id") and not sql.rstrip().upper().endswith("RETURNING ID")
        cur = self.raw.cursor()
        cur.execute(pg_sql, tuple(params))
        return PgCursor(cur, returning_id)

    def executemany(self, sql: str, rows: Sequence[Sequence]) -> None:
        with self.raw.cursor() as cur:
            cur.executemany(translate(sql).removesuffix(" RETURNING id"), [tuple(r) for r in rows])

    def close(self) -> None:
        self.raw.close()

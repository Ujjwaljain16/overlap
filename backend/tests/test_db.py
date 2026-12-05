from app.db import Row, is_postgres, translate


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

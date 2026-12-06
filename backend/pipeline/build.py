"""Validate curated companies, write the committed snapshot, and seed SQLite.

Usage (from backend/):  python -m pipeline.build [--seed]
- reads data/curated/*.json
- fails loudly on any unsourced fact, unknown source kind, bad URL or duplicate person
- prints coverage, including the 'minimum useful founder profile' share (plan §20.5)
- writes data/startups.json; with --seed also loads it into the SQLite database
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
SOURCE_KINDS = {"official_site", "founder_bio", "eng_blog", "careers", "wikipedia", "wikidata", "interview", "press",
                "directory"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BACKGROUND_KINDS = {"education", "employer", "previous_venture", "background"}


class InvalidData(Exception):
    pass


def validate(company: dict) -> list[str]:
    errors = []
    where = company.get("slug", "?")
    for key in ("slug", "name", "website", "why_selected", "sources", "facts", "people"):
        if not company.get(key) and key != "people":
            errors.append(f"{where}: missing {key}")
    if not str(company.get("website", "")).startswith("https://"):
        errors.append(f"{where}: website must be https")
    sources = company.get("sources", {})
    for key, src in sources.items():
        if not str(src.get("url", "")).startswith("https://"):
            errors.append(f"{where}: source {key} needs an https url")
        if src.get("kind") not in SOURCE_KINDS:
            errors.append(f"{where}: source {key} has unknown kind {src.get('kind')}")
        if not DATE.match(str(src.get("retrieved_at", ""))):
            errors.append(f"{where}: source {key} needs retrieved_at YYYY-MM-DD")

    def check_facts(facts: list[dict], owner: str) -> None:
        for fact in facts:
            if not fact.get("kind") or not str(fact.get("value", "")).strip():
                errors.append(f"{owner}: fact without kind/value")
            refs = fact.get("sources") or []
            if not refs:
                errors.append(f"{owner}: unsourced fact {fact.get('kind')}={fact.get('value')}")
            for ref in refs:
                if ref not in sources:
                    errors.append(f"{owner}: fact cites unknown source '{ref}'")

    check_facts(company.get("facts", []), where)
    kinds = {f["kind"] for f in company.get("facts", [])}
    for required in ("product", "sector"):
        if required not in kinds:
            errors.append(f"{where}: company needs a sourced {required}")
    if not company.get("people"):
        errors.append(f"{where}: no founders")
    for person in company.get("people", []):
        owner = f"{where}/{person.get('slug', '?')}"
        if not person.get("name") or not person.get("role"):
            errors.append(f"{owner}: name and role required")
        for ref in person.get("sources") or ["<none>"]:
            if ref not in sources:
                errors.append(f"{owner}: identity cites unknown source '{ref}'")
        check_facts(person.get("facts", []), owner)
    return errors


def minimum_useful(company: dict, person: dict) -> bool:
    """Plan §20.5: sourced identity + role, company product + sector, and a background fact or talking point."""
    kinds = {f["kind"] for f in company["facts"]}
    has_background = any(f["kind"] in BACKGROUND_KINDS for f in person.get("facts", []))
    return bool(person.get("sources")) and {"product", "sector"} <= kinds and (
        has_background or "talking_point" in kinds)


def load_curated() -> list[dict]:
    """Hand-curated companies plus the ones pipeline.import_datasets built from open datasets."""
    companies = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((DATA / "curated").glob("*.json"))]
    companies += [json.loads(p.read_text(encoding="utf-8")) for p in sorted((DATA / "imported").glob("*.json"))]
    errors = [e for c in companies for e in validate(c)]
    people = Counter(p["slug"] for c in companies for p in c.get("people", []))
    errors += [f"duplicate person slug {slug}" for slug, n in people.items() if n > 1]
    slugs = Counter(c["slug"] for c in companies)
    errors += [f"duplicate company slug {slug}" for slug, n in slugs.items() if n > 1]
    if errors:
        raise InvalidData("\n".join(errors))
    return companies


def coverage(companies: list[dict]) -> dict:
    people = [(c, p) for c in companies for p in c["people"]]
    def share(pred) -> str:
        n = sum(1 for c, p in people if pred(c, p))
        return f"{n}/{len(people)}"

    def companies_with(kind: str) -> str:
        return f"{sum(1 for c in companies if any(f['kind'] == kind for f in c['facts']))}/{len(companies)}"

    def person_has(kind: str):
        return lambda _company, person: any(f["kind"] == kind for f in person["facts"])

    return {
        "companies": len(companies),
        "founders": len(people),
        "sectors": dict(Counter(f["value"] for c in companies for f in c["facts"] if f["kind"] == "sector")),
        "stage_known": companies_with("stage"),
        "hiring_signal": companies_with("hiring"),
        "founders_with_education": share(person_has("education")),
        "founders_with_employer": share(person_has("employer")),
        "founders_minimum_useful": share(minimum_useful),
        "sources_by_kind": dict(Counter(s["kind"] for c in companies for s in c["sources"].values())),
    }


def seed(conn: sqlite3.Connection, companies: list[dict]) -> None:
    """Idempotent: upsert by slug/url, then replace each subject's facts."""
    from app.db import transaction

    with transaction(conn):
        for c in companies:
            domain = re.sub(r"^https://(www\.)?", "", c["website"]).split("/")[0]
            conn.execute(
                "INSERT INTO companies(slug, name, website, domain, why_selected) VALUES (?,?,?,?,?) "
                "ON CONFLICT(slug) DO UPDATE SET name=excluded.name, website=excluded.website, "
                "domain=excluded.domain, why_selected=excluded.why_selected",
                (c["slug"], c["name"], c["website"], domain, c["why_selected"]))
            company_id = conn.execute("SELECT id FROM companies WHERE slug=?", (c["slug"],)).fetchone()[0]
            source_ids = {}
            for key, s in c["sources"].items():
                conn.execute(
                    "INSERT INTO sources(url, kind, title, retrieved_at, published_at) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(url) DO UPDATE SET kind=excluded.kind, title=excluded.title, "
                    "retrieved_at=excluded.retrieved_at, published_at=excluded.published_at",
                    (s["url"], s["kind"], s.get("title"), s["retrieved_at"], s.get("published_at")))
                source_ids[key] = conn.execute("SELECT id FROM sources WHERE url=?", (s["url"],)).fetchone()[0]

            def put_facts(subject_type: str, subject_id: int, facts: list[dict], source_ids: dict) -> None:
                conn.execute("DELETE FROM facts WHERE subject_type=? AND subject_id=?", (subject_type, subject_id))
                for f in facts:
                    cur = conn.execute(
                        "INSERT INTO facts(subject_type, subject_id, kind, value, detail) VALUES (?,?,?,?,?)",
                        (subject_type, subject_id, f["kind"], f["value"], f.get("detail")))
                    for ref in f["sources"]:
                        conn.execute("INSERT OR IGNORE INTO fact_sources(fact_id, source_id) VALUES (?,?)",
                                     (cur.lastrowid, source_ids[ref]))

            put_facts("company", company_id, c["facts"], source_ids)
            for p in c["people"]:
                conn.execute(
                    "INSERT INTO people(slug, company_id, name, role) VALUES (?,?,?,?) "
                    "ON CONFLICT(slug) DO UPDATE SET company_id=excluded.company_id, name=excluded.name, "
                    "role=excluded.role", (p["slug"], company_id, p["name"], p["role"]))
                person_id = conn.execute("SELECT id FROM people WHERE slug=?", (p["slug"],)).fetchone()[0]
                identity = [{"kind": "identity", "value": f"{p['role']} at {c['name']}", "sources": p["sources"]}]
                put_facts("person", person_id, identity + p["facts"], source_ids)
        seed_email_summaries(conn)


def seed_email_summaries(conn: sqlite3.Connection) -> int:
    """Load the committed, redacted email-discovery summaries (pipeline.emails writes them), matched by slug."""
    path = DATA / "email_summaries.json"
    if not path.exists():
        return 0
    n = 0
    for slug, s in json.loads(path.read_text(encoding="utf-8")).items():
        row = conn.execute("SELECT id FROM people WHERE slug = ?", (slug,)).fetchone()
        if not row:
            continue
        conn.execute("INSERT INTO email_summaries(person_id, best_label, redacted, summary) VALUES (?, ?, ?, ?) "
                     "ON CONFLICT(person_id) DO UPDATE SET best_label = excluded.best_label, "
                     "redacted = excluded.redacted, summary = excluded.summary",
                     (row[0], s["best_label"], s["redacted"], json.dumps(s["summary"], ensure_ascii=False)))
        n += 1
    return n


def main(argv: list[str]) -> None:
    companies = load_curated()
    snapshot = {"attribution": "Facts curated by Overlap from the cited pages. Funding-round facts via Arthaive "
                               "(CC BY-SA 4.0). Discovery via Startup Portfolios API.",
                "companies": companies}
    # bytes, not write_text: on Windows write_text turns every line ending into CRLF
    (DATA / "startups.json").write_bytes(json.dumps(snapshot, indent=1, ensure_ascii=False).encode("utf-8"))
    print(json.dumps(coverage(companies), indent=1))
    if "--seed" in argv:
        from app.config import load_settings
        from app.db import connect, init_db

        conn = connect(load_settings().db_path)
        init_db(conn)
        seed(conn, companies)
        n = conn.execute("SELECT (SELECT COUNT(*) FROM companies), (SELECT COUNT(*) FROM people), "
                         "(SELECT COUNT(*) FROM facts)").fetchone()
        print(f"seeded: companies={n[0]} people={n[1]} facts={n[2]}")


if __name__ == "__main__":
    main(sys.argv[1:])

"""How good are Overlap's address guesses? Leave-one-out against the founders whose real address we know.

Usage (from backend/, after `python -m pipeline.emails`):  python -m scripts.email_guess_eval

Ground truth is every founder whose address is *published* (official page or the company's own DNS) or
*registered* (Gravatar confirms the exact mailbox). For each one we hide their address and rank candidates
two ways:
  prior     the fixed convention order every founder gets with no evidence (PATTERNS)
  evidence  the order the pipeline would use given the *other* founders' known addresses at that company
            (a co-founder's address reveals the convention)
and report where the real address lands. Only aggregates are printed: no address leaves the database.

Registered founders were found by checking guesses in order, so they favour the prior; they are reported
separately and the headline uses published founders only.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter

from app.config import load_settings
from app.db import connect
from pipeline.emails import PATTERNS, local_for, match_pattern, name_parts


def known_addresses(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT p.id, p.name, p.company_id, s.best_label, f.address FROM email_summaries s "
        "JOIN people p ON p.id = s.person_id JOIN email_findings f ON f.person_id = p.id AND f.rank = 0 "
        "WHERE s.best_label IN ('published', 'registered')").fetchall()
    return [dict(r) for r in rows]


def ranked_guesses(name: str, domain: str, lead: str | None) -> list[str]:
    first, last = name_parts(name)
    order = ([lead] if lead else []) + [p for p in PATTERNS if p != lead]
    out: list[str] = []
    for p in order:
        local = local_for(p, first, last)
        if local and f"{local}@{domain}" not in out:
            out.append(f"{local}@{domain}")
    return out


def position(guesses: list[str], truth: str) -> int | None:
    return guesses.index(truth) + 1 if truth in guesses else None


def evaluate(known: list[dict]) -> dict:
    by_company: dict[int, list[dict]] = {}
    for k in known:
        by_company.setdefault(k["company_id"], []).append(k)
    results = []
    for k in known:
        local, domain = k["address"].split("@")
        local = local.split("+")[0]
        truth = f"{local}@{domain}"
        others = [o for o in by_company[k["company_id"]] if o["id"] != k["id"]]
        lead = next((p for o in others if (p := match_pattern(o["address"].split("@")[0].split("+")[0], o["name"]))),
                    None)
        results.append({"label": k["best_label"], "convention": match_pattern(local, k["name"]),
                        "prior": position(ranked_guesses(k["name"], domain, None), truth),
                        "evidence": position(ranked_guesses(k["name"], domain, lead), truth),
                        "had_cofounder_evidence": lead is not None})
    return {"results": results}


def summarise(results: list[dict], label: str) -> list[str]:
    rs = [r for r in results if r["label"] == label]
    if not rs:
        return [f"No {label} founders."]
    n = len(rs)

    def at(key: str, k: int) -> str:
        hits = sum(1 for r in rs if r[key] and r[key] <= k)
        return f"{hits}/{n} ({100 * hits / n:.0f}%)"

    lines = [f"**{label.title()} founders: {n}**", "",
             "| Ranking | Top-1 | Top-3 | Top-6 | Not in list |", "|---|---|---|---|---|"]
    for key in ("prior", "evidence"):
        missing = sum(1 for r in rs if r[key] is None)
        lines.append(f"| {key} | {at(key, 1)} | {at(key, 3)} | {at(key, 6)} | {missing} |")
    conv = Counter(r["convention"] for r in rs)
    with_cof = sum(1 for r in rs if r["had_cofounder_evidence"])
    lines += ["", "Conventions: " + ", ".join(f"`{k}` × {v}" for k, v in conv.most_common()) +
              f". Founders with a co-founder's known address to learn from: {with_cof}/{n}.", ""]
    return lines


def main() -> None:
    conn = connect(load_settings().db_path)
    out = evaluate(known_addresses(conn))
    lines = ["# Address-guess accuracy (leave-one-out)", ""]
    for label in ("published", "registered"):
        lines += summarise(out["results"], label)
    print("\n".join(lines))
    print(json.dumps({"n": len(out["results"])}))


if __name__ == "__main__":
    main()

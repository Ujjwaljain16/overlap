"""Rank the real database for three invented personas and score the result against hand labels.

Usage (from backend/):  python -m scripts.persona_eval [alpha]
"""

from __future__ import annotations

import json
import sys

from app.compose import angles_for, compose
from app.db import connect, init_db
from app.matching import DEFAULT_ALPHA, User, load_founders, rank
from pipeline.build import DATA, seed
from tests.fixtures.personas import PERSONAS


def precision(rows: list[dict], relevant: set[str], k: int) -> float:
    return sum(1 for r in rows[:k] if r["founder"].company["slug"] in relevant) / k


def main(alpha: float) -> None:
    conn = connect(":memory:")
    init_db(conn)
    seed(conn, json.loads((DATA / "startups.json").read_text(encoding="utf-8"))["companies"])
    founders = load_founders(conn)
    tops = {}
    for name, persona in PERSONAS.items():
        user = User(facts=persona["facts"], answers=persona["answers"])
        rows = rank(user, founders, alpha)
        tops[name] = [r["founder"].slug for r in rows[:10]]
        print(f"\n## {name}  P@5={precision(rows, persona['relevant'], 5):.2f}  "
              f"P@10={precision(rows, persona['relevant'], 10):.2f}")
        for r in rows[:5]:
            f = r["founder"]
            print(f"{r['rank']:>2}. {f.name} ({f.company['name']})  career {r['career_fit']}  shared "
                  f"{r['shared_background']}  known {r['known_signals']}/{r['total_signals']}  - {r['top_reason']}")
        best = rows[0]
        angles = angles_for(best, best["founder"])
        email = compose(user, best["founder"], angles[0], {"name": persona["name"]})
        print(f"\nSubject: {email['subject']}\n{email['body']}\n({len(email['body'].split())} words)")
    names = list(tops)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            print(f"top-10 overlap {a}/{b}: {len(set(tops[a]) & set(tops[b]))}")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_ALPHA)

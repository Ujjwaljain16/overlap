"""Gate for the weekly email refresh: refuse to commit an export that leaks an address or looks like an outage.

Usage (from backend/):  python -m scripts.check_email_export OLD.json NEW.json

1. Privacy: the committed file may hold redacted addresses only (`a•••@acme.com`). Any full address fails.
2. Sanity: if the number of founders with evidence (published, registered, pattern supported) falls by more
   than a third, the likelier cause is a network or provider outage on the runner, not a third of founders
   changing their email, so the refresh is skipped and the old file stays.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ADDRESS_RE = re.compile(r"[A-Za-z0-9._%+-]{2,}@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
STRONG = {"published", "registered", "pattern_supported"}


def leaks(text: str) -> list[str]:
    return ADDRESS_RE.findall(text)


def strong_count(data: dict) -> int:
    return sum(1 for v in data.values() if v["best_label"] in STRONG)


def check(old_text: str, new_text: str) -> list[str]:
    problems = []
    if found := leaks(new_text):
        problems.append(f"{len(found)} unredacted address(es) in the export")
    old, new = strong_count(json.loads(old_text)), strong_count(json.loads(new_text))
    if old and new < old * 2 / 3:
        problems.append(f"founders with evidence fell from {old} to {new}; probably an outage, not real change")
    return problems


def main(argv: list[str]) -> int:
    old_path, new_path = (Path(a) for a in argv[:2])
    problems = check(old_path.read_text(encoding="utf-8"), new_path.read_text(encoding="utf-8"))
    for p in problems:
        print(f"refusing to commit: {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

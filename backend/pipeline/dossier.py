"""Curation aid: print everything we hold about seed companies, to write data/curated/<slug>.json.

Usage (from backend/):  python -m pipeline.dossier [slug ...]
Shows: accelerator record (founders, roles, bios as pointers), latest Arthaive round, and lines from the
fetched official pages that mention a founder or 'founder'. Nothing is written.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from pipeline.fetch import TEXT_DIR, read_seed
from pipeline.shortlist import RAW, norm


def main(slugs: list[str]) -> None:
    acc = {norm(r["name"]): r for r in json.loads((RAW / "startups_india.json").read_text(encoding="utf-8"))}
    text = (RAW / "arthaive_funding.ts").read_text(encoding="utf-8")
    deals: dict[str, dict] = {}
    for d in json.loads(text[text.index("= [") + 2: text.rindex("]") + 1]):
        k = norm(d["company"])
        if k not in deals or d["date"] > deals[k]["date"]:
            deals[k] = d
    for row in read_seed():
        if slugs and row["slug"] not in slugs:
            continue
        key = norm(row["name"])
        print(f"\n################ {row['slug']} | {row['name']} | {row['website']}")
        rec = acc.get(key)
        if rec:
            print(f"accelerator: {rec['source']} {rec.get('program')} year={rec.get('year')} loc={rec.get('location')}")
            print(f"  desc: {(rec.get('description') or '')[:300]}")
            for f in rec.get("founders", []):
                print(f"  founder: {f['name']} | {f.get('role')} | bio: {(f.get('bio') or '')[:400]}")
        deal = deals.get(key)
        if deal:
            print(f"round: {deal['stage']} {deal['date']} {deal['location']} {deal['sourceUrl']}")
        names = [f["name"].split()[0] for f in (rec or {}).get("founders", [])]
        pattern = re.compile(r"(?i)(co-?founder|founded by|\bfounder\b" +
                             "".join(f"|{re.escape(n)}" for n in names) + ")")
        for page in sorted(Path(TEXT_DIR / row["slug"]).glob("*.txt")):
            lines = page.read_text(encoding="utf-8").split("\nLINKS:\n")[0].splitlines()
            url = lines[0].removeprefix("URL: ")
            hits = [i for i, line in enumerate(lines) if pattern.search(line)]
            if hits:
                print(f"  [{url}]")
                for i in hits[:8]:
                    print("    " + " / ".join(x[:220] for x in lines[max(i - 1, 4): i + 2]))


if __name__ == "__main__":
    main(sys.argv[1:])

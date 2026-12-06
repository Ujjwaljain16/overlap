"""Discovery: merge open datasets into a ranked candidate shortlist for curation.

Usage (from backend/):  python -m pipeline.shortlist
Inputs (gitignored, download commands in README.md): data/raw/startups_india.json, data/raw/arthaive_funding.ts
Output: data/shortlist.csv. Only names, links and our own classification; no third-party prose.

The shortlist is ordered by how useful a company would be in Overlap (target sector, founder data available,
recent funding, Bengaluru first). A person still makes the final pick and writes why_selected.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
RAW = DATA / "raw"

SECTORS = {
    "ai": r"\b(ai|artificial intelligence|machine learning|llm|genai|generative|deep learning|computer vision|"
          r"nlp|voice ai|agents?)\b",
    "devtools": r"\b(developer|devtools?|devops|api|observability|infrastructure|database|open source|testing|"
                r"cloud|kubernetes|security|cybersecurity)\b",
    "fintech": r"\b(fintech|payments?|lending|banking|insurtech|credit|wealth|neobank|upi)\b",
    "saas": r"\b(saas|b2b|enterprise|workflow|crm|hr tech|productivity|analytics)\b",
}
EXCLUDE = re.compile(r"\b(acquired|shut ?down|defunct)\b", re.I)
HUBS = ["bengaluru", "bangalore", "mumbai", "gurugram", "gurgaon", "delhi", "hyderabad", "pune", "chennai", "noida"]
GOOD_STAGES = {"Pre-Seed", "Seed", "Pre-Series A", "Series A", "Pre-Series B", "Series B", "Series C"}


NAME_NOISE = re.compile(r"\b(ai|payments?|technologies|technology|tech|labs|inc|india|pvt|private|ltd|limited|"
                        r"io|app|hq)\b\.?")


def norm(name: str) -> str:
    """Match key for the same company across datasets ('Cashfree Payments' == 'Cashfree')."""
    stripped = NAME_NOISE.sub(" ", name.lower())
    return re.sub(r"[^a-z0-9]", "", stripped) or re.sub(r"[^a-z0-9]", "", name.lower())


def sectors_for(text: str) -> list[str]:
    return [s for s, pattern in SECTORS.items() if re.search(pattern, text, re.I)]


def city_of(text: str) -> str:
    low = text.lower()
    for hub in HUBS:
        if hub in low:
            return {"bangalore": "Bengaluru", "gurgaon": "Gurugram"}.get(hub, hub.title())
    return ""


def load_accelerators() -> dict[str, dict]:
    rows = json.loads((RAW / "startups_india.json").read_text(encoding="utf-8"))
    out = {}
    for r in rows:
        if r.get("isExit"):
            continue
        text = " ".join(r.get("tags", [])) + " " + (r.get("description") or "")
        found = sectors_for(text)
        if not found:
            continue
        founders = r.get("founders", [])
        out[norm(r["name"])] = {
            "name": r["name"],
            "website": r.get("website") or "",
            "city": city_of(r.get("location") or ""),
            "sectors": found,
            "year": r.get("year") or "",
            "accelerator": r["source"],
            "program": r.get("program") or "",
            "founders_named": len(founders),
            "founders_with_bio": sum(1 for f in founders if (f.get("bio") or "").strip()),
        }
    return out


def load_arthaive() -> dict[str, dict]:
    text = (RAW / "arthaive_funding.ts").read_text(encoding="utf-8")
    deals = json.loads(text[text.index("= [") + 2: text.rindex("]") + 1])
    latest: dict[str, dict] = {}
    for d in deals:
        key = norm(d["company"])
        if key not in latest or d["date"] > latest[key]["date"]:
            latest[key] = d
    out = {}
    for key, d in latest.items():
        found = sectors_for(" ".join(d["sectors"]) + " " + d.get("description", ""))
        if found and d["date"] >= "2024-01-01" and not EXCLUDE.search(d.get("description", "")):
            out[key] = {"name": d["company"], "city": city_of(d["location"]), "sectors": found,
                        "stage": d["stage"], "round_date": d["date"], "round_source": d["sourceUrl"]}
    return out


def score(row: dict) -> int:
    s = 0
    s += 3 if row["founders_with_bio"] else (1 if row["founders_named"] else 0)
    s += 2 if row["website"] else 0
    s += 2 if row["stage"] in GOOD_STAGES else 0
    s += 2 if row["city"] == "Bengaluru" else (1 if row["city"] else 0)
    s += 1 if row["round_date"] else 0
    return s


def main() -> None:
    acc, art = load_accelerators(), load_arthaive()
    rows = []
    for key in acc.keys() | art.keys():
        a, f = acc.get(key, {}), art.get(key, {})
        row = {
            "key": key,
            "name": a.get("name") or f.get("name"),
            "website": a.get("website", ""),
            "city": a.get("city") or f.get("city", ""),
            "sectors": "|".join(sorted(set(a.get("sectors", [])) | set(f.get("sectors", [])))),
            "stage": f.get("stage", ""),
            "round_date": f.get("round_date", ""),
            "round_source": f.get("round_source", ""),
            "accelerator": a.get("accelerator", ""),
            "program": a.get("program", ""),
            "founders_named": a.get("founders_named", 0),
            "founders_with_bio": a.get("founders_with_bio", 0),
            "in_both": int(bool(a and f)),
        }
        row["score"] = score(row)
        rows.append(row)
    rows.sort(key=lambda r: (-r["score"], -r["in_both"], r["name"].lower()))
    with open(DATA / "shortlist.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    usable = [r for r in rows if r["website"] and r["founders_named"]]
    print(f"candidates={len(rows)} accelerator={len(acc)} arthaive_2024plus={len(art)} in_both="
          f"{sum(r['in_both'] for r in rows)} with_website_and_founders={len(usable)} "
          f"bengaluru={sum(1 for r in usable if r['city'] == 'Bengaluru')}")


if __name__ == "__main__":
    main()

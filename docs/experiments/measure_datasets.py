"""Measure candidate startup datasets for Overlap's database (run from repo root).

Inputs are downloaded to backend/data/raw/ (gitignored; see docs/EXPERIMENTS.md for URLs).
Prints coverage numbers for Indian startups in the target sectors.
"""

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

RAW = Path("backend/data/raw")
csv.field_size_limit(sys.maxsize if sys.maxsize < 2**31 else 2**31 - 1)

TARGET = re.compile(
    r"\b(ai|artificial intelligence|machine learning|ml|llm|genai|generative|developer|devtools?|devops|api|"
    r"infrastructure|observability|database|data|saas|b2b|enterprise|software|fintech|payments?|lending|"
    r"banking|security|cloud)\b",
    re.I,
)
EDU = re.compile(r"\b(IIT|IIM|BITS|NIT|IIIT|ISB|universit|college|institute|stanford|berkeley|harvard|mit\b|"
                 r"b\.?tech|m\.?tech|mba|ph\.?d|b\.?e\.?|graduat)", re.I)
EMP = re.compile(r"\b(previously|formerly|ex-|worked at|was at|before (founding|starting)|led .* at|"
                 r"engineer at|manager at|google|microsoft|amazon|meta|facebook|flipkart|uber|goldman|mckinsey)",
                 re.I)


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("technologies", "").replace("labs", ""))


def pct(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "0/0"


def accelerators() -> set[str]:
    rows = json.loads((RAW / "startups_india.json").read_text(encoding="utf-8"))
    active = [r for r in rows if not r.get("isExit")]
    target = [r for r in active if TARGET.search(" ".join(r.get("tags", [])) + " " + (r.get("description") or ""))]
    founders = [f for r in target for f in r.get("founders", [])]
    bios = [f for f in founders if (f.get("bio") or "").strip()]
    print("## Startup Portfolios API (accelerators), by-country/india.json")
    print("  companies:", len(rows), "| not exited:", len(active), "| target-sector:", len(target))
    print("  by source:", dict(Counter(r["source"] for r in target)))
    print("  website:", pct(sum(1 for r in target if r.get("website")), len(target)))
    print("  >=1 founder named:", pct(sum(1 for r in target if r.get("founders")), len(target)))
    print("  founder bios:", pct(len(bios), len(founders)))
    print("  bios mentioning education:", pct(sum(1 for f in bios if EDU.search(f["bio"])), len(bios)))
    print("  bios mentioning past employer:", pct(sum(1 for f in bios if EMP.search(f["bio"])), len(bios)))
    print("  founding year >= 2018:", pct(sum(1 for r in target if (r.get("year") or 0) >= 2018), len(target)))
    return {norm(r["name"]) for r in target}


def yc_hf() -> set[str]:
    with open(RAW / "yc_companies_hf.csv", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if "India" in (r["Country"] + r["All Locations"] + r["Location"])]
    active = [r for r in rows if r["Status"] == "Active"]
    target = [r for r in active if TARGET.search(" ".join([r["Industry"], r["Subindustry"], r["Industries"],
                                                            r["Tags"], r["One Liner"]]))]
    founders = [(r[f"Founder {i} Name"], r[f"Founder {i} Bio"]) for r in target for i in range(1, 7)
                if r.get(f"Founder {i} Name")]
    bios = [b for _, b in founders if b.strip()]
    print("## datahiveai/ycombinator-companies (HF, CC BY-NC, snapshot 2025-09)")
    print("  India companies:", len(rows), "| active:", len(active), "| target-sector:", len(target))
    print("  website:", pct(sum(1 for r in target if r["Website"]), len(target)))
    print("  team size:", pct(sum(1 for r in target if r["Team Size"]), len(target)))
    print("  is hiring:", pct(sum(1 for r in target if r["Is Hiring"].lower() == "true"), len(target)))
    print("  founders named:", len(founders), "| with bio:", pct(len(bios), len(founders)))
    print("  bios mentioning education:", pct(sum(1 for b in bios if EDU.search(b)), len(bios)))
    print("  bios mentioning past employer:", pct(sum(1 for b in bios if EMP.search(b)), len(bios)))
    return {norm(r["Company Name"]) for r in target}


def arthaive() -> set[str]:
    text = (RAW / "arthaive_funding.ts").read_text(encoding="utf-8")
    deals = json.loads(text[text.index("= [") + 2: text.rindex("]") + 1])
    latest: dict[str, dict] = {}
    for deal in deals:
        key = norm(deal["company"])
        if key not in latest or deal["date"] > latest[key]["date"]:
            latest[key] = deal
    target = {k: v for k, v in latest.items()
              if TARGET.search(" ".join(v["sectors"]) + " " + v.get("description", ""))}
    since = {k: v for k, v in target.items() if v["date"] >= "2024-01-01"}
    print("## Arthaive funding records (CC BY-SA 4.0 data)")
    print("  deals:", len(deals), "| unique companies:", len(latest), "| target-sector companies:", len(target))
    print("  target-sector with a deal since 2024:", len(since))
    print("  latest stage of those:", dict(Counter(v["stage"] for v in since.values()).most_common(8)))
    print("  city of those:", dict(Counter(v["location"] for v in since.values()).most_common(6)))
    print("  date range:", min(d["date"] for d in deals), "to", max(d["date"] for d in deals))
    print("  founder names / websites: not in schema")
    return set(since)


def awesome() -> set[str]:
    lines = (RAW / "awesome_india.md").read_text(encoding="utf-8").splitlines()
    header = [c.strip() for c in next(line for line in lines if line.startswith("| Company")).strip("|").split("|")]
    rows = [[c.strip() for c in line.strip("|").split("|")] for line in lines
            if line.startswith("|") and not line.startswith("| Company") and not line.startswith("| ---")]
    print("## AwesomeIndiaStartups (BSD-3, last push 2024-03)")
    print("  rows:", len(rows), "| columns:", header)
    return {norm(r[0]) for r in rows if r}


if __name__ == "__main__":
    acc, yc, art, aw = accelerators(), yc_hf(), arthaive(), awesome()
    print("## Overlap between target-sector sets (normalised names)")
    print("  accelerators & YC-HF:", len(acc & yc), "| accelerators & Arthaive(2024+):", len(acc & art),
          "| YC-HF & Arthaive(2024+):", len(yc & art), "| awesome & Arthaive(2024+):", len(aw & art))

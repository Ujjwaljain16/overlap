"""Build company/founder records from the downloaded datasets instead of researching each one from scratch.

Usage (from backend/):  python -m pipeline.import_datasets [limit]

Inputs (backend/data/raw/, download commands in README.md):
  startups_india.json          accelerator portfolios (founders, roles, bios, YC/accelerator page URLs)
  yc_companies_hf.csv          YC companies with founder titles and bios
  arthaive_funding.ts          Indian funding rounds with the source article URL
  contacts/koushith_yc_all.csv YC status (active / acquired / inactive), used to drop dead companies

Output: data/imported/<slug>.json in the same format as data/curated/, so build.py validates and seeds both.
Every fact cites the record it came from. Founder facts are short derived values (an institution, a past
employer), not copied bios. Hand-curated companies always win over imported ones with the same name.
"""

from __future__ import annotations

import ast
import csv
import json
import re
import sys
from collections import Counter
from urllib.parse import urlparse, urlunparse

from app.cv import normalise_institution
from app.matching import topics_in
from pipeline.build import DATA, validate
from pipeline.shortlist import EXCLUDE, city_of, norm, sectors_for

RAW = DATA / "raw"
OUT = DATA / "imported"
RETRIEVED = "2026-12-05"  # the day the dataset snapshots were downloaded

STAGE = {"Pre-Seed": "early", "Seed": "early", "Pre-Series A": "early", "Angel": "early", "Series A": "growth",
         "Pre-Series B": "growth", "Series B": "growth", "Series C": "late", "Series D": "late", "Series E": "late"}

ROLE_WORDS = (r"engineer|developer|manager|lead|scientist|director|head|consultant|analyst|intern|vp|architect|"
              r"designer|researcher|associate|founder|co-founder|cto|ceo|product|partner|principal|member")
EMPLOYER_RE = re.compile(
    r"\b(?:ex[- ]|formerly (?:at|with) |previously (?:at|with) |worked (?:at|with|for) |was (?:at|with) |"
    r"spent \w+ years? at |(?:" + ROLE_WORDS + r")[\w ,&-]{0,30}? at )"
    r"([A-Z][\w&.'-]*(?:\s(?:[A-Z][\w&.'-]*|of|&)){0,3})")
NOT_EMPLOYERS = re.compile(r"^(?:The|A|An|India|Indian|IIT|IIM|NIT|BITS|University|Stanford|Harvard|MIT|CMU|KAIST|"
                           r"YC|Y Combinator|Bengaluru|Bangalore|Mumbai|Delhi|He|She|They|His|Her|Their|HFT|"
                           r"CoNLL|NeurIPS|ICML|ACL|EMNLP|Current|Currently)\b|"
                           r"\b(?:AVP|VP|Founder|Co-founder|CEO|CTO|COO|CFO|Head|Product|Engineering|Manager)\b")
GENERIC_EDU = {"National Institute of Technology", "Indian Institute of Technology", "Birla Institute of Technology"}


def clean_url(url: str) -> str:
    if not url:
        return ""
    p = urlparse(url if "//" in url else "https://" + url)
    if not p.hostname:
        return ""
    return urlunparse(("https", p.netloc, p.path.rstrip("/"), "", "", ""))


def person_name(name: str) -> str:
    """'SAMAY JAIN' / 'shubham sharma' -> 'Samay Jain' / 'Shubham Sharma'; mixed case ('Aakash N S') is kept."""
    name = " ".join(name.split())
    return name.title() if name.isupper() or name.islower() else name


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def parse_py(value: str):
    """Several accelerator fields are Python reprs ("[{'name': ...}]")."""
    if not isinstance(value, str):
        return value
    try:
        return ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return None


def employers_in(bio: str, own: str) -> list[str]:
    found = []
    for m in EMPLOYER_RE.finditer(bio):
        name = re.split(r"\.\s|\n", m.group(1))[0].strip(" .,'")
        name = re.split(r"\s(?:and|where|as|in|for|before|after|from|to|with)\s", name)[0]
        if len(name) < 2 or NOT_EMPLOYERS.search(name) or norm(name) == norm(own) or normalise_institution(name):
            continue
        if name not in found:
            found.append(name)
    return found[:4]


def education_in(bio: str) -> list[str]:
    found = []
    for chunk in re.split(r"[.;]|\band\b", bio):
        inst = normalise_institution(chunk)
        if inst and " & " in inst:
            inst = inst.split(" & ")[0]
        if inst and inst not in found and len(inst) <= 60 and inst not in GENERIC_EDU \
                and not re.match(r"(?i)ex\b", inst):
            found.append(inst)
    return found[:3]


def load() -> dict[str, dict]:
    companies: dict[str, dict] = {}

    for r in json.loads((RAW / "startups_india.json").read_text(encoding="utf-8")):
        if str(r.get("isExit")) == "True" or str(r.get("status", "")).lower() in ("inactive", "acquired"):
            continue
        tags = parse_py(r.get("tags")) or []
        c = companies.setdefault(norm(r["name"]), {"founders": {}})
        c.update(name=r["name"], website=clean_url(r.get("website", "")), location=r.get("location") or "",
                 description=r.get("description") or "", tags=" ".join(tags), program=r.get("program") or "",
                 directory=clean_url(r.get("sourceUrl", "")), hiring=str(r.get("isHiring")) == "True",
                 yc_stage=r.get("stage") or "")
        for f in parse_py(r.get("founders")) or []:
            if f.get("name"):
                c["founders"][norm(f["name"])] = {"name": f["name"].strip(), "role": f.get("role") or "Founder",
                                                  "bio": f.get("bio") or ""}

    csv.field_size_limit(2**31 - 1)
    for r in csv.DictReader(open(RAW / "yc_companies_hf.csv", encoding="utf-8")):
        if r["Country"] != "IN" or r["Status"] != "Active":
            continue
        c = companies.setdefault(norm(r["Company Name"]), {"founders": {}})
        c.setdefault("name", r["Company Name"])
        c["website"] = c.get("website") or clean_url(r["Website"])
        c["location"] = c.get("location") or r["Location"]
        c["description"] = c.get("description") or r["One Liner"]
        c["tags"] = (c.get("tags", "") + " " + r["Tags"].replace(";", " ") + " " + r["Industry"]).strip()
        c["program"] = c.get("program") or f"YC {r['Batch']}"
        c["directory"] = c.get("directory") or f"https://www.ycombinator.com/companies/{r['Slug']}"
        c["hiring"] = c.get("hiring") or r["Is Hiring"] == "True"
        c["yc_stage"] = c.get("yc_stage") or r["Stage"]
        for i in range(1, 7):
            name = (r.get(f"Founder {i} Name") or "").strip()
            if not name:
                continue
            f = c["founders"].setdefault(norm(name), {"name": name, "role": "", "bio": ""})
            f["role"] = f["role"] or r.get(f"Founder {i} Title") or "Founder"
            bio = r.get(f"Founder {i} Bio") or ""
            if len(bio) > len(f["bio"]):
                f["bio"] = bio

    dead = {norm(r["Company Name"]) for r in csv.DictReader(open(RAW / "contacts" / "koushith_yc_all.csv",
                                                                 encoding="utf-8"))
            if r["Status"] in ("Inactive", "Acquired")}
    for key in dead & companies.keys():
        companies[key]["dead"] = True

    text = (RAW / "arthaive_funding.ts").read_text(encoding="utf-8")
    for d in json.loads(text[text.index("= [") + 2: text.rindex("]") + 1]):
        c = companies.get(norm(d["company"]))
        if c is not None and d["date"] > c.get("round", {}).get("date", ""):
            c["round"] = d
    return companies


def to_record(key: str, c: dict) -> dict | None:
    text = f"{c.get('description', '')} {c.get('tags', '')}"
    sectors = sectors_for(text + " " + " ".join((c.get("round") or {}).get("sectors", [])))
    if c.get("dead") or not c.get("website") or not c["founders"] or not sectors or not c.get("description"):
        return None
    if EXCLUDE.search(text):
        return None
    slug = slugify(c["name"])
    sources = {"home": {"url": c["website"], "kind": "official_site", "title": f"{c['name']} website",
                        "retrieved_at": RETRIEVED}}
    if c.get("directory"):
        sources["directory"] = {"url": c["directory"], "kind": "directory",
                                "title": f"{c.get('program') or 'Accelerator'} company page (via dataset snapshot)",
                                "retrieved_at": RETRIEVED}
    rnd = c.get("round")
    if rnd and clean_url(rnd.get("sourceUrl", "")):
        sources["round"] = {"url": clean_url(rnd["sourceUrl"]), "kind": "press",
                            "title": f"{rnd['stage']} round (via Arthaive, CC BY-SA 4.0)",
                            "retrieved_at": RETRIEVED, "published_at": rnd["date"][:10]}
    src = ["directory"] if "directory" in sources else ["home"]

    product = re.sub(r"\s+", " ", c["description"]).strip()
    if len(product) > 160:
        product = product[:160].rsplit(" ", 1)[0] + "…"
    facts = [{"kind": "product", "value": product, "sources": src}]
    facts += [{"kind": "sector", "value": s, "sources": src} for s in sectors]
    facts += [{"kind": "domain", "value": t, "sources": src} for t in sorted(topics_in(text))]
    city = city_of(c.get("location", "") + " " + (rnd or {}).get("location", ""))
    if city:
        facts.append({"kind": "city", "value": city, "sources": src})
    if rnd and rnd["stage"] in STAGE and "round" in sources:
        facts.append({"kind": "stage", "value": STAGE[rnd["stage"]],
                      "detail": f"{rnd['stage']} round, {rnd['date'][:7]}", "sources": ["round"]})
    elif c.get("yc_stage") in ("Early", "Growth"):
        facts.append({"kind": "stage", "value": c["yc_stage"].lower(), "detail": "accelerator directory stage",
                      "sources": src})
    if c.get("hiring"):
        facts.append({"kind": "hiring", "value": "listed as hiring in its accelerator directory", "sources": src})

    people, seen = [], set()
    for f in c["founders"].values():
        pslug = f"{slugify(f['name'])}-{slug}"
        if pslug in seen:
            continue
        seen.add(pslug)
        pfacts = [{"kind": "education", "value": e, "sources": src} for e in education_in(f["bio"])]
        pfacts += [{"kind": "employer", "value": e, "sources": src} for e in employers_in(f["bio"], c["name"])]
        people.append({"slug": pslug, "name": person_name(f["name"]), "role": f["role"][:60] or "Founder",
                       "sources": src, "facts": pfacts})

    parts = [", ".join(sectors), (f"{rnd['stage']} {rnd['date'][:7]}" if rnd else c.get("program", "")), city]
    return {"slug": slug, "name": c["name"], "website": c["website"], "tier": "imported",
            "why_selected": "Auto-imported from open datasets: " + " · ".join(p for p in parts if p),
            "discovered_via": "Startup Portfolios API + YC companies dataset + Arthaive",
            "sources": sources, "facts": facts, "people": people}


def score(rec: dict) -> int:
    kinds = Counter(f["kind"] for f in rec["facts"])
    background = sum(1 for p in rec["people"] for f in p["facts"])
    return (3 * min(background, 3) + 2 * ("stage" in kinds) + 2 * ("round" in rec["sources"])
            + ("hiring" in kinds) + min(kinds["domain"], 2) + 2 * any(f["value"] == "Bengaluru" for f in rec["facts"]))


def main(argv: list[str]) -> None:
    limit = int(argv[0]) if argv else 80
    curated = {norm(json.loads(p.read_text(encoding="utf-8"))["name"]) for p in (DATA / "curated").glob("*.json")}
    records = []
    for key, c in load().items():
        if key in curated:
            continue
        rec = to_record(key, c)
        if rec and not validate(rec):
            records.append(rec)
    records.sort(key=lambda r: (-score(r), r["name"].lower()))
    chosen = records[:limit]
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.json"):
        old.unlink()
    for rec in chosen:
        (OUT / f"{rec['slug']}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    people = [p for r in chosen for p in r["people"]]
    with_bg = sum(1 for p in people if p["facts"])
    staged = sum(1 for r in chosen if any(f["kind"] == "stage" for f in r["facts"]))
    print(f"eligible={len(records)} written={len(chosen)} founders={len(people)} "
          f"founders_with_background={with_bg} stage_known={staged} "
          f"with_round={sum(1 for r in chosen if 'round' in r['sources'])}")


if __name__ == "__main__":
    main(sys.argv[1:])

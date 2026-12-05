"""Step 1 of the data pipeline: fetch a few official pages per seed company for curation.

Usage (from backend/):  python -m pipeline.fetch [slug ...]

Writes readable text dumps to data/cache/text/<slug>/ so a person can review them and write
data/curated/<slug>.json with sourced facts. Pages disallowed by robots.txt are skipped and logged.
"""

from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

from app.net import BlockedByRobots, Fetcher, FetchError, html_to_text

DATA = Path(__file__).resolve().parent.parent / "data"
TEXT_DIR = DATA / "cache" / "text"

CANDIDATE_PATHS = ["/", "/about", "/about-us", "/company", "/team", "/careers", "/contact"]
LINK_HINTS = ("about", "team", "company", "career", "jobs", "contact", "founder", "story", "blog", "engineering")


def read_seed() -> list[dict]:
    with open(DATA / "seed.csv", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def same_site(url: str, base: str) -> bool:
    a, b = urlparse(url).hostname or "", urlparse(base).hostname or ""
    return a.removeprefix("www.") == b.removeprefix("www.")


def fetch_company(fetcher: Fetcher, row: dict) -> dict:
    base = row["website"].rstrip("/")
    out_dir = TEXT_DIR / row["slug"]
    out_dir.mkdir(parents=True, exist_ok=True)
    log = {"slug": row["slug"], "fetched": [], "skipped": []}
    queue = [base + p for p in CANDIDATE_PATHS]
    seen: set[str] = set()
    while queue and len(log["fetched"]) < 8:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        try:
            page = fetcher.get(url)
        except BlockedByRobots:
            log["skipped"].append({"url": url, "reason": "robots.txt"})
            continue
        except FetchError as exc:
            log["skipped"].append({"url": url, "reason": str(exc)})
            continue
        if page.status != 200:
            log["skipped"].append({"url": url, "reason": f"HTTP {page.status}"})
            continue
        text, links, title = html_to_text(page.text)
        name = urlparse(page.final_url).path.strip("/").replace("/", "_") or "home"
        (out_dir / f"{name}.txt").write_text(
            f"URL: {page.final_url}\nRETRIEVED: {page.retrieved_at}\nTITLE: {title}\n\n{text}\n\nLINKS:\n"
            + "\n".join(f"{h} | {t}" for h, t in links if h),
            encoding="utf-8",
        )
        log["fetched"].append({"url": page.final_url, "chars": len(text), "retrieved_at": page.retrieved_at})
        if url == base + "/":
            for href, anchor in links:
                full = urljoin(base + "/", href)
                hint = (href + " " + anchor).lower()
                if same_site(full, base) and any(h in hint for h in LINK_HINTS) and full not in seen:
                    queue.insert(0, full.split("#")[0])
    (out_dir / "_log.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    return log


def main(slugs: list[str]) -> None:
    rows = [r for r in read_seed() if not slugs or r["slug"] in slugs]
    started = time.monotonic()
    with Fetcher() as fetcher:
        for row in rows:
            log = fetch_company(fetcher, row)
            print(f"{row['slug']:<14} fetched={len(log['fetched'])} skipped={len(log['skipped'])}")
        print(f"requests={fetcher.requests_made} elapsed={time.monotonic() - started:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1:])

"""How does a commercial email finder compare with Overlap's free method? (EXPERIMENTS E10)

Usage (from backend/, after `python -m pipeline.emails --cold`, with HUNTER_API_KEY set):
    python -m scripts.hunter_compare [residual_sample_size]

Two groups go to Hunter's Email Finder:
  known     every founder whose address we know (published or Gravatar-registered): does Hunter agree?
  residual  a seeded random sample of "domain OK" founders, where we only have a guess: how many does a paid
            finder resolve, and does its answer match our first guess?
Hunter charges a credit only when it finds an address, so the run stops before the free allowance runs out.
Only aggregates are printed; no address leaves the database except in the request Hunter needs.
"""

from __future__ import annotations

import os
import random
import sys
import time
from collections import Counter

import httpx

from app.config import load_settings
from app.db import connect
from pipeline.emails import name_parts

API = "https://api.hunter.io/v2"
SEED = 10


def founders(conn, label: str) -> list[dict]:
    rows = conn.execute(
        "SELECT p.id, p.name, s.best_label, f.address FROM email_summaries s "
        "JOIN people p ON p.id = s.person_id JOIN email_findings f ON f.person_id = p.id AND f.rank = 0 "
        "WHERE s.best_label = ? ORDER BY p.id", (label,)).fetchall()
    return [dict(r) for r in rows]


def credits_left(client: httpx.Client) -> float:
    return client.get(f"{API}/account").json()["data"]["requests"]["credits"]["remaining"]


def find(client: httpx.Client, name: str, domain: str) -> dict:
    first, last = name_parts(name)
    params = {"domain": domain}
    if first and last:
        params |= {"first_name": first, "last_name": last}
    else:
        params["full_name"] = name
    r = client.get(f"{API}/email-finder", params=params)
    if r.status_code == 404 or (r.status_code == 200 and not r.json()["data"].get("email")):
        return {"email": None}
    r.raise_for_status()
    d = r.json()["data"]
    return {"email": d["email"].lower(), "score": d.get("score"),
            "status": (d.get("verification") or {}).get("status"), "sources": len(d.get("sources") or [])}


def main() -> None:
    key = os.environ.get("HUNTER_API_KEY")
    if not key:
        sys.exit("HUNTER_API_KEY is not set")
    sample = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    conn = connect(load_settings().db_path)
    known = founders(conn, "published") + founders(conn, "registered")
    residual = founders(conn, "domain_ok")
    # A fixed seed keeps the sample reproducible; this isn't security-sensitive.
    residual = random.Random(SEED).sample(residual, min(sample, len(residual)))  # noqa: S311

    results = []
    with httpx.Client(headers={"X-API-KEY": key}, timeout=30) as client:
        budget = credits_left(client)
        print(f"credits before: {budget:.0f}; known {len(known)}, residual sample {len(residual)}")
        for group, people in (("known", known), ("residual", residual)):
            for p in people:
                if budget < 2:
                    print("stopping: free allowance nearly used")
                    break
                local, domain = p["address"].lower().split("@")
                ours = f"{local.split('+')[0]}@{domain}"
                h = find(client, p["name"], domain)
                if h["email"]:
                    budget -= 1
                results.append({"group": group, "label": p["best_label"], "found": bool(h["email"]),
                                "same": h["email"] == ours, "score": h.get("score"),
                                "status": h.get("status"), "sources": h.get("sources", 0)})
                time.sleep(0.3)
        after = credits_left(client)

    for group in ("known", "residual"):
        rs = [r for r in results if r["group"] == group]
        found = [r for r in rs if r["found"]]
        same = sum(r["same"] for r in found)
        print(f"\n## {group}: {len(rs)} founders")
        print(f"Hunter found an address: {len(found)}/{len(rs)}")
        print(f"same as ours: {same}/{len(found)}  different: {len(found) - same}/{len(found)}")
        print("verification:", dict(Counter(r["status"] for r in found)))
        print("with public sources:", sum(1 for r in found if r["sources"]), "/", len(found))
        scores = sorted(r["score"] for r in found if r["score"] is not None)
        if scores:
            print(f"score min/median/max: {scores[0]}/{scores[len(scores) // 2]}/{scores[-1]}")
        if group == "known":
            for label in ("published", "registered"):
                sub = [r for r in rs if r["label"] == label]
                print(f"  {label}: found {sum(r['found'] for r in sub)}/{len(sub)}, "
                      f"agree {sum(r['same'] for r in sub)}/{len(sub)}")
    print(f"\ncredits after: {after:.0f}")


if __name__ == "__main__":
    main()

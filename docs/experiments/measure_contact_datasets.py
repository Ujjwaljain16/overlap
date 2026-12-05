"""E11: what do datasets that ship contact emails actually contain? (run from repo root)

Inputs in backend/data/raw/contacts/ (gitignored, not redistributed):
  koushith_yc_all.csv     https://github.com/Koushith/YC-startups (yc_funded_startups_all.csv)
  rummage_yc_s2024.csv    https://huggingface.co/datasets/RummageLabs/ycombinator_s2024
Prints aggregates only, never an address.
"""

import csv
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path("backend").resolve()))
from pipeline.emails import ROLE_LOCALS, match_pattern  # noqa: E402

RAW = Path("backend/data/raw/contacts")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
OURS = {"appsmith", "bolna", "cashfree", "clueso", "codeparrot", "decentro", "drdroid", "sarvam", "signoz",
        "truefoundry"}


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def host(url: str) -> str:
    return (urlparse(url if "//" in url else "https://" + url).hostname or "").removeprefix("www.")


def classify(address: str, founders: list[str], website: str) -> str:
    local, domain = address.lower().split("@", 1)
    if any(match_pattern(local, f) for f in founders):
        kind = "founder_name"
    elif local in ROLE_LOCALS:
        kind = "role"
    else:
        kind = "other"
    site = host(website)
    on_domain = bool(site) and (domain == site or domain.endswith("." + site))
    return kind + ("" if on_domain else "_offdomain")


def measure(name: str, rows: list[dict], *, country, founders, website, contact) -> None:
    india = [r for r in rows if country(r)]
    print(f"\n## {name}: {len(rows)} rows, India {len(india)}")
    for label, subset in (("all", rows), ("India", india)):
        with_email = [r for r in subset if EMAIL.search(contact(r) or "")]
        kinds = Counter(classify(a, founders(r), website(r)) for r in with_email
                        for a in set(EMAIL.findall(contact(r))))
        print(f"{label}: rows with an email {len(with_email)}/{len(subset)}; addresses by kind {dict(kinds)}")
    ours = sorted({n for r in rows for n in OURS if norm(r.get('Company Name') or r.get('company') or '') == n})
    print(f"overlap with our 10 curated companies: {ours or 'none'}")


def main() -> None:
    csv.field_size_limit(2**31 - 1)
    k = list(csv.DictReader(open(RAW / "koushith_yc_all.csv", encoding="utf-8")))
    print("Koushith columns:", list(k[0].keys()))
    measure("Koushith/YC-startups", k,
            country=lambda r: "india" in (r.get("Country", "") + r.get("Region", "") + r.get("Location", "")).lower(),
            founders=lambda r: [], website=lambda r: r.get("Website", ""), contact=lambda r: r.get("Emails", ""))
    print("Koushith status values:", Counter(r.get("Status") for r in k).most_common(5))

    rm = list(csv.DictReader(open(RAW / "rummage_yc_s2024.csv", encoding="utf-8-sig")))
    measure("RummageLabs YC S2024", rm,
            country=lambda r: "india" in r.get("headquarters", "").lower(),
            founders=lambda r: [f.strip() for f in r.get("founders", "").split(",") if f.strip()],
            website=lambda r: r.get("website", ""), contact=lambda r: r.get("contact", ""))


if __name__ == "__main__":
    main()

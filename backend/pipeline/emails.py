"""Founder email discovery: evidence, not guesses dressed up as facts.

Usage (from backend/):  python -m pipeline.emails [--cold]

For each company it reads a handful of the company's own pages (home, about, team, contact, careers, privacy,
security.txt), collects addresses on the company's domain, reads the domain's public DNS records (MX, the DMARC
report addresses in _dmarc.<domain> TXT, the SOA zone contact), and checks the domain's MX records. Each founder then
gets the best evidence level we can honestly claim:

  published          the founder's own address appears on an official page (link + retrieval date), in the
                     company's own DNS records (DMARC report address, SOA zone contact), or in a Hacker News post
                     that mentions the company (often a "Who is hiring?" comment inviting applicants to write)
  registered         a guessed address has a Gravatar account: someone verified this exact mailbox with Gravatar
                     (looked up by SHA-256 hash, as the Gravatar API is meant to be used)
  pattern_supported  another founder's published address reveals the company's naming convention
  domain_ok          the domain receives mail (MX), but this mailbox is a guess
  no_mail_routing    the domain has no MX records
  unknown            the domain couldn't be checked

No email is sent and no mailbox is probed over SMTP. Individual addresses stay in the local, gitignored database;
the repo gets aggregates and redacted examples (docs/EMAIL_REPORT.md).

--cold ignores the page cache (pages go to a throwaway folder) so the run measures real request counts and time.
"""

from __future__ import annotations

import hashlib
import html as _html
import json
import re
import sqlite3
import sys
import tempfile
import time
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import dns.exception
import dns.resolver

from app.config import load_settings
from app.db import connect, init_db, now, transaction
from app.net import BlockedByRobots, Fetcher, FetchError, html_to_text

PAGE_PATHS = ["/", "/about", "/about-us", "/team", "/company", "/contact", "/contact-us", "/careers",
              "/privacy", "/privacy-policy", "/.well-known/security.txt",
              # India's IT Rules 2021 make platforms name a Grievance Officer with contact details; at small
              # startups that is often a founder, published on the terms or grievance page.
              "/terms", "/terms-of-service", "/terms-and-conditions", "/legal", "/grievance", "/press"]
LINK_HINTS = ("contact", "about", "team", "privacy", "career", "jobs", "company", "terms", "legal", "grievance",
              "press")
MAX_PAGES = 20
WORKERS = 8  # companies scanned in parallel; each host is still throttled to one request per second

ROLE_LOCALS = {
    "hello", "hi", "hey", "contact", "info", "support", "help", "care", "sales", "team", "careers", "jobs", "hr",
    "hiring", "talent", "recruit", "recruiting", "press", "media", "pr", "marketing", "partners", "partnerships",
    "founders", "founder", "security", "privacy", "legal", "grievance", "compliance", "billing", "accounts",
    "finance", "admin", "noreply", "no-reply", "dpo", "abuse", "investors", "community", "feedback", "ops",
    "business", "enquiries", "enquiry", "queries", "office", "nodal", "escalation", "dev", "developers", "api",
}
# Conventions tried for a founder, most common first. The order is a prior, not a measurement; the report
# shows which conventions this sample actually confirmed.
PATTERNS = ["first", "first.last", "firstlast", "f.last", "flast", "first_last", "last", "firstl", "last.first"]

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}")
OBFUSCATED_RE = re.compile(r"([A-Za-z0-9._%+-]+)\s*[\[(]\s*at\s*[\])]\s*([A-Za-z0-9-]+)\s*[\[(]\s*dot\s*[\])]\s*"
                           r"([A-Za-z]{2,24})", re.I)
CFEMAIL_RE = re.compile(r'data-cfemail="([0-9a-fA-F]+)"')
ASSET_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")


def ascii_lower(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def name_parts(name: str) -> tuple[str, str]:
    tokens = [t for t in re.split(r"[^a-z]+", ascii_lower(name)) if t]
    return (tokens[0], tokens[-1]) if len(tokens) > 1 else (tokens[0] if tokens else "", "")


def local_for(pattern: str, first: str, last: str) -> str | None:
    if not first or (not last and pattern != "first"):
        return None
    if pattern == "first":
        return first
    return {"first.last": f"{first}.{last}", "firstlast": f"{first}{last}", "f.last": f"{first[0]}.{last}",
            "flast": f"{first[0]}{last}", "first_last": f"{first}_{last}", "last": last,
            "firstl": f"{first}{last[0]}", "last.first": f"{last}.{first}"}[pattern]


def match_pattern(local: str, name: str) -> str | None:
    first, last = name_parts(name)
    for p in PATTERNS:
        if local_for(p, first, last) == local:
            return p
    return None


def decode_cfemail(hexstr: str) -> str:
    key = int(hexstr[:2], 16)
    return "".join(chr(int(hexstr[i:i + 2], 16) ^ key) for i in range(2, len(hexstr), 2))


def extract_addresses(html: str) -> set[str]:
    found = {m.group(0) for m in EMAIL_RE.finditer(html)}
    found |= {decode_cfemail(h) for h in CFEMAIL_RE.findall(html)}
    found |= {f"{a}@{b}.{c}" for a, b, c in OBFUSCATED_RE.findall(html)}
    return {a.lower().strip(".") for a in found if not a.lower().endswith(ASSET_SUFFIXES)}


TAG_RE = re.compile(r"<[^>]+>")


def context_of(html: str, address: str, width: int = 160) -> str:
    """Plain text around the first mention of an address (for the identity check; never stored in the repo).

    The address may only appear inside a tag (a mailto: href with shortened link text), so fall back to the raw
    HTML and strip tags from the window."""
    for source in (re.sub(r"\s+", " ", TAG_RE.sub(" ", html)), html):
        unescaped = _html.unescape(source)
        i = unescaped.lower().find(address.lower())
        if i >= 0:
            window = unescaped[max(0, i - width * 2): i + len(address) + width * 2]
            return re.sub(r"\s+", " ", TAG_RE.sub(" ", window))
    # Obfuscated forms ("rohit [at] acme [dot] com"): anchor on the local part followed by an "at".
    local = re.escape(address.split("@")[0])
    m = re.search(rf"\b{local}\s*(?:@|[\[(]\s*at\s*[\])])", _html.unescape(html), re.I)
    if m:
        text = _html.unescape(html)
        return re.sub(r"\s+", " ", TAG_RE.sub(" ", text[max(0, m.start() - width * 2): m.end() + width * 2]))
    return ""


FOUNDER_WORDS = {"founder", "cofounder", "co-founder", "ceo", "cto", "coo"}


def identity_of(name: str, context: str) -> str:
    """How firmly the text around an address ties it to this founder:
    'name_beside'      first and last name both appear near it;
    'named_founder'    their first name and a founder title appear ("our cofounder Smiti ... contact her at");
    'convention_only'  the match rests on the address fitting their name's shape."""
    first, last = name_parts(name)
    text = ascii_lower(context)
    words = set(re.split(r"[^a-z]+", text))
    if first and last and first in words and last in words:
        return "name_beside"
    if first and first in words and any(w in text for w in FOUNDER_WORDS):
        return "named_founder"
    return "convention_only"


def domain_of(website: str) -> str:
    return (urlparse(website).hostname or "").removeprefix("www.")


def on_domain(address: str, domain: str) -> bool:
    host = address.rsplit("@", 1)[-1]
    return host == domain or host.endswith("." + domain)


def redact(address: str) -> str:
    local, domain = address.split("@", 1)
    return f"{local[0]}{'•' * 3}@{domain}"


def mail_provider(hosts: list[str]) -> str:
    joined = " ".join(hosts).lower()
    for needle, label in (("google", "Google Workspace"), ("outlook", "Microsoft 365"), ("zoho", "Zoho"),
                          ("secureserver", "GoDaddy"), ("mimecast", "Mimecast"), ("proofpoint", "Proofpoint")):
        if needle in joined:
            return label
    return "other" if hosts else "none"


def check_mx(domain: str, attempts: int = 3) -> tuple[str, list[str]]:
    """MX status. Timeouts are retried: one slow resolver answer shouldn't label a company "unknown"."""
    for attempt in range(attempts):
        try:
            answers = dns.resolver.resolve(domain, "MX", lifetime=8)
            hosts = sorted(str(r.exchange).rstrip(".") for r in answers)
            return ("ok" if hosts else "none"), hosts
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            return "none", []
        except (dns.resolver.NoNameservers, dns.exception.Timeout):
            if attempt < attempts - 1:
                time.sleep(2 * (attempt + 1))
    return "unknown", []


DMARC_MAILTO_RE = re.compile(r"mailto:([^,;!\s]+)", re.I)


def normal_local(address: str) -> str:
    """`jayesh+dmarc@x.com` -> `jayesh`: sub-addressing tags aren't part of the mailbox name."""
    return address.split("@")[0].split("+")[0]


def dns_addresses(domain: str) -> dict[str, dict]:
    """Addresses the company itself publishes in DNS: DMARC rua/ruf report recipients and the SOA zone contact.

    DNS is public infrastructure meant to be queried; nothing is fetched from anyone's website. Small startups
    often point DMARC reports at a founder's own mailbox, which is strong evidence the mailbox exists."""
    found: dict[str, dict] = {}
    retrieved = now()
    try:
        for r in dns.resolver.resolve(f"_dmarc.{domain}", "TXT", lifetime=8):
            txt = b"".join(r.strings).decode("utf-8", "ignore")
            for addr in DMARC_MAILTO_RE.findall(txt):
                addr = addr.lower().strip(".")
                if on_domain(addr, domain):
                    found.setdefault(addr, {"url": f"dns:_dmarc.{domain} TXT", "retrieved_at": retrieved,
                                            "kind": "dmarc"})
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers, dns.exception.Timeout):
        pass
    try:
        rname = str(dns.resolver.resolve(domain, "SOA", lifetime=8)[0].rname).rstrip(".")
        local, _, host = rname.replace("\\.", "\x00").partition(".")
        addr = f"{local.replace(chr(0), '.')}@{host}".lower()
        if host and on_domain(addr, domain):
            found.setdefault(addr, {"url": f"dns:{domain} SOA", "retrieved_at": retrieved, "kind": "soa"})
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers, dns.exception.Timeout):
        pass
    return found


def hn_addresses(fetcher: Fetcher, domain: str) -> dict[str, dict]:
    """On-domain addresses in Hacker News comments and posts that mention the domain, via HN's official Algolia
    API. Founders post "Who is hiring?" comments ending in "email me at rohit@company.com": an explicit
    invitation to job-seekers, which is exactly who uses Overlap. Each address keeps its post link, date and text
    around it (for the identity check)."""
    found: dict[str, dict] = {}
    for tag in ("comment", "story"):
        url = f"https://hn.algolia.com/api/v1/search?query=%22{domain}%22&tags={tag}&hitsPerPage=50"
        try:
            page = fetcher.get_api(url)
        except FetchError:
            continue
        if page.status != 200:
            continue
        try:
            hits = json.loads(page.text).get("hits", [])
        except ValueError:
            continue
        for h in hits:
            text = " ".join(filter(None, (h.get("comment_text"), h.get("story_text"), h.get("title"))))
            for address in extract_addresses(text):
                if on_domain(address, domain):
                    found.setdefault(address, {
                        "url": f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                        "retrieved_at": now(), "kind": "hn", "posted": (h.get("created_at") or "")[:10],
                        "context": context_of(text, address)})
    return found


# Whole-page names only, at most one folder deep ("/company/team"), so blog posts mentioning a team are skipped.
WAYBACK_PATH_RE = re.compile(r"^(?:/[a-z-]+)?/(?:our-)?"
                             r"(?:founders?|team|people|leadership|about(?:-us)?|contact(?:-us)?)"
                             r"(?:\.html?|\.php)?$", re.I)
WAYBACK_MAX_SNAPSHOTS = 4


def wayback_addresses(fetcher: Fetcher, domain: str) -> dict[str, dict]:
    """On-domain addresses on the company's *own* past team, about and contact pages, via the Internet Archive.

    Early-stage sites often listed founders' personal mailboxes before switching to hello@. The evidence is still
    the company's own page, just an older copy, so each hit keeps the snapshot URL and date. We take the oldest
    snapshot of up to four matching paths (founder/team pages first) and skip any path the company's robots.txt
    disallows today."""
    cdx = (f"https://web.archive.org/cdx/search/cdx?url={domain}/*&output=json&fl=timestamp,original"
           "&filter=statuscode:200&filter=mimetype:text/html&collapse=urlkey&limit=2000")
    try:
        page = fetcher.get_api(cdx)
        rows = json.loads(page.text)[1:] if page.status == 200 and page.text.strip() else []
    except (FetchError, ValueError):
        return {}
    oldest: dict[str, tuple[str, str]] = {}
    for stamp, original in sorted(rows):
        path = urlparse(original).path.rstrip("/").lower()
        if WAYBACK_PATH_RE.match(path) and path not in oldest:
            oldest[path] = (stamp, original)
    rank = ("founder", "team", "people", "leadership", "contact", "about")
    picked = sorted(oldest.items(), key=lambda kv: next(i for i, w in enumerate(rank) if w in kv[0]))
    found: dict[str, dict] = {}
    for _, (stamp, original) in picked[:WAYBACK_MAX_SNAPSHOTS]:
        live = "https://" + original.split("://", 1)[-1]
        try:
            if not fetcher.allowed(live):
                continue
            snap = fetcher.get_api(f"https://web.archive.org/web/{stamp}id_/{original}")
        except FetchError:
            continue
        if snap.status != 200:
            continue
        for address in extract_addresses(snap.text):
            if on_domain(address, domain):
                found.setdefault(address, {
                    "url": f"https://web.archive.org/web/{stamp}/{original}", "retrieved_at": snap.retrieved_at,
                    "kind": "wayback", "posted": f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}",
                    "context": context_of(snap.text, address)})
    return found


def convention_hint(locals_: list[str]) -> str | None:
    """Guess a naming convention from staff addresses whose owner we can't name (weak: `ravi` could be `first`
    or a nickname). Dotted `a.b` -> first.last / f.last; plain letters -> first."""
    votes: Counter[str] = Counter()
    for loc in locals_:
        if re.fullmatch(r"[a-z]{2,}\.[a-z]{2,}", loc):
            votes["first.last"] += 1
        elif re.fullmatch(r"[a-z]\.[a-z]{2,}", loc):
            votes["f.last"] += 1
        elif re.fullmatch(r"[a-z]{3,12}", loc):
            votes["first"] += 1
    return votes.most_common(1)[0][0] if votes else None


SHARED_FOUNDER_LOCALS = {"founders", "founder", "cofounders", "ceo"}


@dataclass
class CompanyRun:
    slug: str
    domain: str
    pages_ok: list[dict] = field(default_factory=list)
    pages_skipped: list[dict] = field(default_factory=list)
    addresses: dict[str, dict] = field(default_factory=dict)  # address -> {url, retrieved_at}
    mx: str = "unknown"
    mx_hosts: list[str] = field(default_factory=list)


def scan_company(fetcher: Fetcher, slug: str, website: str) -> CompanyRun:
    run = CompanyRun(slug, domain_of(website))
    base = website.rstrip("/")
    queue = [base + p for p in PAGE_PATHS]
    seen: set[str] = set()
    while queue and len(run.pages_ok) < MAX_PAGES:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        try:
            page = fetcher.get(url)
        except BlockedByRobots:
            run.pages_skipped.append({"url": url, "reason": "robots.txt"})
            continue
        except FetchError as exc:
            run.pages_skipped.append({"url": url, "reason": str(exc)[:80]})
            continue
        if page.status != 200:
            run.pages_skipped.append({"url": url, "reason": f"HTTP {page.status}"})
            continue
        run.pages_ok.append({"url": page.final_url, "retrieved_at": page.retrieved_at})
        for address in extract_addresses(page.text):
            if on_domain(address, run.domain):
                run.addresses.setdefault(address, {"url": page.final_url, "retrieved_at": page.retrieved_at,
                                                   "context": context_of(page.text, address)})
        if url == base + "/":
            _, links, _ = html_to_text(page.text)
            for href, text in links:
                full = urljoin(url, href or "").split("#")[0].rstrip("/")
                same = domain_of(full) == run.domain
                if same and any(h in (full + " " + text).lower() for h in LINK_HINTS):
                    queue.append(full)
    run.mx, run.mx_hosts = check_mx(run.domain)
    for address, where in dns_addresses(run.domain).items():
        run.addresses.setdefault(address, where)
    for address, where in hn_addresses(fetcher, run.domain).items():
        run.addresses.setdefault(address, where)
    for address, where in wayback_addresses(fetcher, run.domain).items():
        run.addresses.setdefault(address, where)
    return run


def classify(run: CompanyRun, founders: list[dict]) -> list[dict]:
    """Return per-founder results: best level, candidates with evidence, and which convention was seen."""
    published: dict[int, tuple[str, dict, str]] = {}
    convention = None
    staff, shared = [], None
    for address, where in sorted(run.addresses.items()):
        local = normal_local(address)
        hit = False
        for f in founders:
            p = match_pattern(local, f["name"])
            if p and f["id"] not in published:
                published[f["id"]] = (address, where, p)
                convention = convention or p
                hit = True
        if hit:
            continue
        if local in SHARED_FOUNDER_LOCALS:
            shared = shared or (address, where)
        elif local not in ROLE_LOCALS and not any(r in local for r in ("noreply", "dmarc", "postmaster")):
            staff.append(local)
    hint = None if convention else convention_hint(staff)
    results = []
    for f in founders:
        first, last = name_parts(f["name"])
        candidates = []
        if f["id"] in published:
            address, where, p = published[f["id"]]
            identity = identity_of(f["name"], where.get("context", ""))
            source = {k: v for k, v in where.items() if k != "context"}
            candidates.append({"address": address, "published": "yes", "pattern": "published", "rank": 0,
                               "evidence": {"source": source, "convention": p, "identity": identity}})
            level = "published"
        else:
            lead = convention or hint
            order = ([lead] if lead else []) + [p for p in PATTERNS if p != lead]
            seen: set[str] = set()
            for rank, p in enumerate(order):
                local = local_for(p, first, last)
                # Two conventions can give the same address (one-word names): keep the higher-ranked one.
                if local and local not in seen:
                    seen.add(local)
                    if p == convention:
                        why = "co-founder's published address"
                    elif p == hint:
                        why = "staff addresses at this domain use this convention (owner unnamed, unverified)"
                    else:
                        why = "common founder convention (unverified)"
                    candidates.append({"address": f"{local}@{run.domain}", "published": "no",
                                       "pattern": "supported" if p == convention else "guess", "rank": rank,
                                       "evidence": {"convention": p, "from": why}})
            level = ("pattern_supported" if convention else
                     {"ok": "domain_ok", "none": "no_mail_routing"}.get(run.mx, "unknown"))
        results.append({"person_id": f["id"], "name": f["name"], "level": level, "candidates": candidates,
                        "convention": published.get(f["id"], (None, None, None))[2],
                        "hint": hint if f["id"] not in published and not convention else None,
                        "shared_inbox": shared})
    return results


GRAVATAR_MAX_CANDIDATES = 6


def gravatar_url(address: str) -> str:
    digest = hashlib.sha256(address.strip().lower().encode()).hexdigest()
    return f"https://gravatar.com/avatar/{digest}?d=404&s=8"


def gravatar_registered(fetcher: Fetcher, address: str) -> bool | None:
    """True if Gravatar serves an avatar for this exact address (d=404 means no default image), None if unknown.

    Gravatar only shows an avatar after the owner verifies the address, so a hit means the mailbox exists or
    existed. It doesn't prove the owner is the founder: a first-name address could belong to a namesake."""
    try:
        page = fetcher.get_api(gravatar_url(address))
    except FetchError:
        return None
    return True if page.status == 200 else False if page.status == 404 else None


def confirm_registered(results: list[dict], check) -> int:
    """Upgrade founders whose guessed or pattern-supported candidate has a registered account.

    `check(address) -> bool | None`. Candidates are tried in rank order, so the hit is the most likely
    convention that is also confirmed. Published founders are left alone (already the strongest evidence)."""
    upgraded = 0
    for r in results:
        if r["level"] not in ("pattern_supported", "domain_ok"):
            continue
        for i, c in enumerate(r["candidates"][:GRAVATAR_MAX_CANDIDATES]):
            if check(c["address"]):
                c["evidence"] = {**c["evidence"], "registered": "gravatar",
                                 "source": {"url": "gravatar:sha256", "kind": "gravatar", "retrieved_at": now()}}
                r["candidates"].insert(0, r["candidates"].pop(i))
                for rank, cand in enumerate(r["candidates"]):
                    cand["rank"] = rank
                r["level"] = "registered"
                upgraded += 1
                break
    return upgraded


def store(conn: sqlite3.Connection, run: CompanyRun, results: list[dict]) -> None:
    checked = now()
    with transaction(conn):
        for r in results:
            conn.execute("DELETE FROM email_findings WHERE person_id = ?", (r["person_id"],))
            for c in r["candidates"]:
                conn.execute(
                    "INSERT INTO email_findings(person_id, address, published, pattern, domain_mx, mailbox, rank, "
                    "evidence, checked_at) VALUES (?, ?, ?, ?, ?, 'not_checked', ?, ?, ?)",
                    (r["person_id"], c["address"], c["published"], c["pattern"], run.mx, c["rank"],
                     _json({**c["evidence"], "mx_provider": mail_provider(run.mx_hosts)}), checked))
            best = r["candidates"][0] if r["candidates"] else None
            conn.execute(
                "INSERT INTO email_summaries(person_id, best_label, redacted, summary) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(person_id) DO UPDATE SET best_label = excluded.best_label, "
                "redacted = excluded.redacted, summary = excluded.summary",
                (r["person_id"], r["level"], redact(best["address"]) if best else None,
                 _json({"domain": run.domain, "mx": run.mx, "mx_provider": mail_provider(run.mx_hosts),
                        "pages_checked": len(run.pages_ok), "checked_at": checked,
                        "source": best["evidence"].get("source") if best else None,
                        "identity": best["evidence"].get("identity") if best else None,
                        # The hint orders guesses; once a candidate is confirmed it no longer explains the order.
                        "convention_hint": r.get("hint") if r["level"] == "domain_ok" else None,
                        "shared_inbox": redact(r["shared_inbox"][0]) if r.get("shared_inbox") else None})))


SUMMARIES = Path(__file__).resolve().parent.parent / "data" / "email_summaries.json"


def export_summaries(conn: sqlite3.Connection, path: Path = SUMMARIES) -> int:
    """Write the redacted per-founder summaries (label, `a•••@domain`, domain/MX facts) keyed by founder slug.

    This file is committed so a fresh clone and the hosted app show the discovery results. Full addresses
    stay in email_findings in the local database and never leave it."""
    rows = conn.execute("SELECT p.slug, s.best_label, s.redacted, s.summary FROM email_summaries s "
                        "JOIN people p ON p.id = s.person_id ORDER BY p.slug").fetchall()
    data = {r["slug"]: {"best_label": r["best_label"], "redacted": r["redacted"], "summary": json.loads(r["summary"])}
            for r in rows}
    path.write_bytes((json.dumps(data, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return len(data)


def _json(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False)


def main(argv: list[str]) -> None:
    cold = "--cold" in argv
    settings = load_settings()
    conn = connect(settings.db_path)
    init_db(conn)
    companies = conn.execute("SELECT id, slug, website FROM companies ORDER BY slug").fetchall()
    tmp = tempfile.TemporaryDirectory() if cold else None
    started = time.perf_counter()
    runs, all_results = [], []
    fetcher_kwargs = {"cache_dir": Path(tmp.name), "use_cache": False} if tmp else {}
    founders_of = {c["id"]: [dict(r) for r in conn.execute("SELECT id, name FROM people WHERE company_id = ?",
                                                            (c["id"],))] for c in companies}

    def research(c: sqlite3.Row) -> tuple[CompanyRun, list[dict], float]:
        t0 = time.perf_counter()
        run = scan_company(fetcher, c["slug"], c["website"])
        results = classify(run, founders_of[c["id"]])
        if run.mx == "ok":
            confirm_registered(results, lambda a: gravatar_registered(fetcher, a))
        return run, results, time.perf_counter() - t0

    with Fetcher(**fetcher_kwargs) as fetcher, ThreadPoolExecutor(max_workers=WORKERS) as pool:
        # Network work runs in parallel across companies; database writes stay on this thread, in company order.
        for run, results, took in pool.map(research, companies):
            store(conn, run, results)
            runs.append((run, results, took))
            all_results += results
            print(f"{run.slug:<12} pages {len(run.pages_ok):>2} skipped {len(run.pages_skipped):>2} "
                  f"addresses {len(run.addresses):>2} mx {run.mx:<7} {mail_provider(run.mx_hosts):<17} "
                  f"{Counter(r['level'] for r in results)}", flush=True)
        requests = fetcher.requests_made
    elapsed = time.perf_counter() - started
    if tmp:
        tmp.cleanup()
    export_summaries(conn)
    from pipeline.email_report import write_report
    path = write_report(runs, all_results, requests=requests, elapsed=elapsed, cold=cold,
                        ran_at=datetime.now(UTC).isoformat(timespec="seconds"))
    print(f"\n{len(all_results)} founders, {requests} HTTP requests, {elapsed:.0f}s. Report: {path}")


if __name__ == "__main__":
    main(sys.argv[1:])

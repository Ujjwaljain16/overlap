"""Polite, SSRF-safe HTTP fetching for the offline data pipeline and email discovery.

Only public https URLs are fetched, every redirect hop is re-validated, robots.txt is honoured,
each host is rate limited, and responses are cached on disk so re-runs don't hit sites again.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import socket
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx

USER_AGENT = "OverlapResearchBot/0.1 (student assignment; respects robots.txt)"
TIMEOUT_S = 10.0
MAX_REDIRECTS = 3
MAX_BYTES = 3_000_000
MIN_INTERVAL_S = 1.0

CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache"
API_ALLOWLIST = ("https://en.wikipedia.org/w/api.php?", "https://www.wikidata.org/w/api.php?",
                 "https://query.wikidata.org/sparql?",
                 "https://gravatar.com/avatar/",  # public avatar API, looked up by hash (pipeline.emails)
                 "https://hn.algolia.com/api/v1/",  # Hacker News' official search API (pipeline.emails)
                 # Internet Archive's documented CDX and raw-snapshot endpoints (pipeline.emails)
                 "https://web.archive.org/cdx/search/cdx?", "https://web.archive.org/web/")


# Hosts built for high-volume API traffic get a shorter, still gentle interval. Gravatar is a global avatar CDN
# serving every page that shows an avatar; five lookups a second is far below normal page-load traffic. The
# Internet Archive asks bulk users to go slowly, so it gets a longer one.
HOST_INTERVAL_S = {"gravatar.com": 0.2, "web.archive.org": 1.5}
# The archive's index queries are slow (10-30 s is normal), so it gets a longer read timeout.
HOST_TIMEOUT_S = {"web.archive.org": 45.0}


class FetchError(Exception):
    pass


class BlockedByRobots(FetchError):
    pass


@dataclass
class Page:
    url: str
    final_url: str
    status: int
    text: str
    retrieved_at: str


def assert_public_https(url: str) -> None:
    """Reject anything that isn't https to a host resolving only to public addresses."""
    parts = urlparse(url)
    if parts.scheme != "https" or not parts.hostname:
        raise FetchError(f"only https URLs are allowed: {url}")
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise FetchError(f"cannot resolve {parts.hostname}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise FetchError(f"{parts.hostname} resolves to non-public address {ip}")


class Fetcher:
    def __init__(self, cache_dir: Path = CACHE_DIR, use_cache: bool = True):
        self.cache_dir = cache_dir
        self.use_cache = use_cache
        self._last_hit: dict[str, float] = {}
        # Thread-safe politeness: one lock per host, held across the wait, so parallel workers crawling different
        # companies run at full speed while any one host still sees at most one request per MIN_INTERVAL_S.
        self._host_locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()
        self._robots: dict[str, RobotFileParser | None] = {}
        self.requests_made = 0
        self.client = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,*/*;q=0.5"},
            timeout=TIMEOUT_S,
            follow_redirects=False,
        )

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> Fetcher:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _throttle(self, host: str) -> None:
        with self._locks_guard:
            lock = self._host_locks.setdefault(host, threading.Lock())
        with lock:
            wait = HOST_INTERVAL_S.get(host, MIN_INTERVAL_S) - (time.monotonic() - self._last_hit.get(host, 0.0))
            if wait > 0:
                time.sleep(wait)
            self._last_hit[host] = time.monotonic()

    def _raw_get(self, url: str) -> tuple[int, str, str]:
        """GET with manual, re-validated redirects. Returns (status, final_url, body)."""
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            assert_public_https(current)
            self._throttle(urlparse(current).hostname or "")
            with self._locks_guard:
                self.requests_made += 1
            resp = self.client.get(current, timeout=HOST_TIMEOUT_S.get(urlparse(current).hostname or "", TIMEOUT_S))
            if resp.is_redirect and "location" in resp.headers:
                current = urljoin(current, resp.headers["location"])
                continue
            body = resp.content[:MAX_BYTES].decode(resp.encoding or "utf-8", errors="replace")
            return resp.status_code, current, body
        raise FetchError(f"too many redirects: {url}")

    def _robots_for(self, url: str) -> RobotFileParser | None:
        parts = urlparse(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            parser = RobotFileParser()
            try:
                status, _, body = self._raw_get(origin + "/robots.txt")
            except (FetchError, httpx.HTTPError):
                status, body = 0, ""
            if status == 200:
                parser.parse(body.splitlines())
                self._robots[origin] = parser
            elif status in (401, 403):
                # robots.txt itself forbidden: treat the whole site as off-limits
                parser.parse(["User-agent: *", "Disallow: /"])
                self._robots[origin] = parser
            else:
                self._robots[origin] = None  # no robots.txt: allowed
        return self._robots[origin]

    def allowed(self, url: str) -> bool:
        robots = self._robots_for(url)
        return robots is None or robots.can_fetch(USER_AGENT, url)

    def get_api(self, url: str) -> Page:
        """Official, documented APIs (Wikimedia) are governed by their API policy, not robots.txt,
        which targets crawlers. Only allowlisted API endpoints may skip the robots check."""
        if not url.startswith(API_ALLOWLIST):
            raise FetchError(f"not an allowlisted API endpoint: {url}")
        path = self._cache_path(url)
        if self.use_cache and path.exists():
            return Page(**json.loads(path.read_text(encoding="utf-8")))
        try:
            status, final_url, body = self._raw_get(url)
        except httpx.HTTPError as exc:
            raise FetchError(f"{url}: {exc.__class__.__name__}") from exc
        page = Page(url, final_url, status, body, datetime.now(UTC).isoformat(timespec="seconds"))
        if status == 200:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(page.__dict__), encoding="utf-8")
        return page

    def _cache_path(self, url: str) -> Path:
        return self.cache_dir / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")

    def get(self, url: str) -> Page:
        path = self._cache_path(url)
        if self.use_cache and path.exists():
            return Page(**json.loads(path.read_text(encoding="utf-8")))
        if not self.allowed(url):
            raise BlockedByRobots(url)
        try:
            status, final_url, body = self._raw_get(url)
        except httpx.HTTPError as exc:
            raise FetchError(f"{url}: {exc.__class__.__name__}") from exc
        page = Page(url, final_url, status, body, datetime.now(UTC).isoformat(timespec="seconds"))
        if status == 200:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(page.__dict__), encoding="utf-8")
        return page


class _TextAndLinks(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "template"}
    BLOCK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "section", "article", "tr", "header",
             "footer"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.links: list[tuple[str, str]] = []
        self._skip_depth = 0
        self._href: str | None = None
        self._anchor_text: list[str] = []
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip_depth += 1
        elif tag == "a":
            self._href = dict(attrs).get("href")
            self._anchor_text = []
        elif tag == "title":
            self._in_title = True
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._anchor_text).strip()))
            self._href = None
        elif tag == "title":
            self._in_title = False
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._skip_depth:
            return
        if self._in_title:
            self.title += data.strip()
            return
        self.parts.append(data)
        if self._href is not None:
            self._anchor_text.append(data.strip())


def html_to_text(html: str) -> tuple[str, list[tuple[str, str]], str]:
    """Visible text (one block per line), links as (href, anchor text), and the page title."""
    parser = _TextAndLinks()
    parser.feed(html)
    lines = (" ".join(chunk.split()) for chunk in "".join(parser.parts).split("\n"))
    text = "\n".join(line for line in lines if line)
    return text, parser.links, parser.title

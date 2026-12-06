import copy

import pytest

from app.db import connect, init_db
from app.net import FetchError, assert_public_https
from pipeline.build import load_curated, minimum_useful, seed, validate

GOOD = {
    "slug": "acme",
    "name": "Acme",
    "website": "https://acme.example",
    "why_selected": "test",
    "sources": {"s": {"url": "https://acme.example/about", "kind": "official_site", "retrieved_at": "2026-12-05"}},
    "facts": [
        {"kind": "product", "value": "Widgets API", "sources": ["s"]},
        {"kind": "sector", "value": "devtools", "sources": ["s"]},
    ],
    "people": [{"slug": "a-b", "name": "A B", "role": "Co-founder", "sources": ["s"],
                "facts": [{"kind": "education", "value": "IIT Delhi", "sources": ["s"]}]}],
}


def test_valid_company_passes():
    assert validate(GOOD) == []


def test_unsourced_fact_is_rejected():
    bad = copy.deepcopy(GOOD)
    bad["people"][0]["facts"].append({"kind": "employer", "value": "Google", "sources": []})
    assert any("unsourced fact" in e for e in validate(bad))


def test_fact_citing_unknown_source_is_rejected():
    bad = copy.deepcopy(GOOD)
    bad["facts"][0]["sources"] = ["nope"]
    assert any("unknown source" in e for e in validate(bad))


def test_company_needs_product_and_sector():
    bad = copy.deepcopy(GOOD)
    bad["facts"] = bad["facts"][:1]
    assert any("sector" in e for e in validate(bad))


def test_minimum_useful_profile_requires_background_or_talking_point():
    person = copy.deepcopy(GOOD["people"][0])
    assert minimum_useful(GOOD, person)
    person["facts"] = []
    assert not minimum_useful(GOOD, person)


def test_committed_curated_data_is_valid():
    companies = load_curated()
    assert len(companies) >= 10


def test_seed_is_idempotent():
    conn = connect(":memory:")
    init_db(conn)
    companies = load_curated()
    seed(conn, companies)
    first = conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
    seed(conn, companies)
    assert conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0] == first
    orphans = conn.execute(
        "SELECT COUNT(*) FROM facts f WHERE NOT EXISTS (SELECT 1 FROM fact_sources s WHERE s.fact_id = f.id)"
    ).fetchone()[0]
    assert orphans == 0


@pytest.mark.parametrize("url", ["http://example.com", "https://127.0.0.1/", "https://localhost/", "file:///etc/passwd"])
def test_fetcher_refuses_non_public_or_non_https(url):
    with pytest.raises(FetchError):
        assert_public_https(url)


def test_throttle_spaces_one_host_but_not_different_hosts(monkeypatch):
    import threading
    import time

    import app.net as net

    monkeypatch.setattr(net, "MIN_INTERVAL_S", 0.2)
    f = net.Fetcher(use_cache=False)
    hits: dict[str, list[float]] = {"a": [], "b": []}

    def hit(host):
        f._throttle(host)
        hits[host].append(time.monotonic())

    threads = [threading.Thread(target=hit, args=(h,)) for h in ("a", "a", "a", "b")]
    start = time.monotonic()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    a = sorted(hits["a"])
    # Windows' monotonic clock ticks about every 15 ms, so allow that much slack on a 0.2 s spacing.
    assert all(later - earlier >= 0.17 for earlier, later in zip(a, a[1:], strict=False))
    assert hits["b"][0] - start < 0.15  # another host isn't held up by host "a"
    f.close()

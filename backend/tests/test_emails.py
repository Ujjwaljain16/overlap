from pipeline.emails import CompanyRun, classify, decode_cfemail, extract_addresses, match_pattern, on_domain, redact

FOUNDERS = [{"id": 1, "name": "Asha Bose"}, {"id": 2, "name": "Ravi Kumar Iyer"}]


def test_extracts_plain_mailto_obfuscated_and_cloudflare():
    # Cloudflare stores the address XOR-ed with the first byte as the key.
    key = 0x42
    encoded = f"{key:02x}" + "".join(f"{ord(c) ^ key:02x}" for c in "asha@acme.example")
    html = (f'<a href="mailto:Hello@Acme.example">mail</a> careers [at] acme [dot] example '
            f'<span data-cfemail="{encoded}"></span> logo@2x.png')
    found = extract_addresses(html)
    assert {"hello@acme.example", "careers@acme.example", "asha@acme.example"} <= found
    assert not any(a.endswith(".png") for a in found)
    assert decode_cfemail(encoded) == "asha@acme.example"


def test_domain_and_name_matching():
    assert on_domain("a@mail.acme.example", "acme.example")
    assert not on_domain("a@acme.example.evil.test", "acme.example")
    assert match_pattern("asha.bose", "Asha Bose") == "first.last"
    assert match_pattern("riyer", "Ravi Kumar Iyer") == "flast"
    assert match_pattern("hello", "Asha Bose") is None
    assert redact("asha@acme.example") == "a•••@acme.example"


def test_published_address_supports_cofounder_pattern():
    run = CompanyRun("acme", "acme.example", mx="ok", mx_hosts=["aspmx.l.google.com"],
                     addresses={"asha.bose@acme.example": {"url": "https://acme.example/contact",
                                                           "retrieved_at": "2026-12-05"},
                                "hello@acme.example": {"url": "https://acme.example", "retrieved_at": "2026-12-05"}})
    by_id = {r["person_id"]: r for r in classify(run, FOUNDERS)}
    assert by_id[1]["level"] == "published"
    assert by_id[1]["candidates"][0]["evidence"]["source"]["url"].endswith("/contact")
    assert by_id[2]["level"] == "pattern_supported"
    assert by_id[2]["candidates"][0]["address"] == "ravi.iyer@acme.example"
    assert by_id[2]["candidates"][0]["pattern"] == "supported"
    assert all(c["pattern"] == "guess" for c in by_id[2]["candidates"][1:])


def test_no_evidence_is_labelled_by_mail_routing():
    for mx, level in (("ok", "domain_ok"), ("none", "no_mail_routing"), ("unknown", "unknown")):
        run = CompanyRun("acme", "acme.example", mx=mx)
        results = classify(run, FOUNDERS)
        assert {r["level"] for r in results} == {level}
        assert all(c["pattern"] == "guess" for r in results for c in r["candidates"])


def test_role_addresses_are_not_mistaken_for_founders():
    run = CompanyRun("acme", "acme.example", mx="ok",
                     addresses={"founders@acme.example": {"url": "u", "retrieved_at": "d"}})
    assert {r["level"] for r in classify(run, FOUNDERS)} == {"domain_ok"}


def test_single_word_names_only_use_the_first_name_pattern():
    assert match_pattern("prajwal", "Prajwal") == "first"
    assert match_pattern("p.x", "Prajwal") is None


def test_summaries_round_trip_without_full_addresses(tmp_path, monkeypatch):
    """The committed summaries file carries only redacted addresses, and a fresh database is seeded from it."""
    import json

    import pipeline.build as build
    from app.db import connect, init_db
    from pipeline.emails import export_summaries
    from tests.test_pipeline import GOOD

    conn = connect(":memory:")
    init_db(conn)
    build.seed(conn, [GOOD])
    pid = conn.execute("SELECT id FROM people WHERE slug = 'a-b'").fetchone()[0]
    conn.execute("INSERT INTO email_summaries(person_id, best_label, redacted, summary) VALUES (?, ?, ?, ?)",
                 (pid, "published", redact("ab@acme.example"), json.dumps({"domain": "acme.example", "mx": "ok"})))
    out = tmp_path / "email_summaries.json"
    assert export_summaries(conn, out) == 1
    text = out.read_text(encoding="utf-8")
    assert "ab@acme.example" not in text and "a•••@acme.example" in text

    monkeypatch.setattr(build, "DATA", tmp_path)
    fresh = connect(":memory:")
    init_db(fresh)
    build.seed(fresh, [GOOD])
    row = fresh.execute("SELECT best_label, redacted FROM email_summaries").fetchone()
    assert tuple(row) == ("published", "a•••@acme.example")


def test_initial_surnames_do_not_repeat_candidates():
    # "Aakash N S": 'flast' and 'firstl' patterns both give "as"-style collisions; the DB key is (person, address)
    run = CompanyRun("jovian", "jovian.example", mx="ok")
    [r] = classify(run, [{"id": 1, "name": "Aakash N S"}])
    addresses = [c["address"] for c in r["candidates"]]
    assert len(addresses) == len(set(addresses))


class _Txt:
    def __init__(self, s: str):
        self.strings = [s.encode()]


class _Soa:
    def __init__(self, rname: str):
        self.rname = rname


def test_dns_records_yield_dmarc_and_soa_addresses(monkeypatch):
    import pipeline.emails as em

    def fake_resolve(name, rtype, lifetime=8):
        if rtype == "TXT" and name == "_dmarc.acme.example":
            return [_Txt("v=DMARC1; p=none; rua=mailto:asha+dmarc@acme.example!10m,"
                         "mailto:x@dmarc-vendor.test; ruf=mailto:ops@acme.example")]
        if rtype == "SOA":
            return [_Soa(r"ravi\.iyer.acme.example.")]
        raise em.dns.resolver.NoAnswer()

    monkeypatch.setattr(em.dns.resolver, "resolve", fake_resolve)
    found = em.dns_addresses("acme.example")
    assert set(found) == {"asha+dmarc@acme.example", "ops@acme.example", "ravi.iyer@acme.example"}
    assert found["asha+dmarc@acme.example"]["kind"] == "dmarc"
    assert found["ravi.iyer@acme.example"]["url"] == "dns:acme.example SOA"


def test_dmarc_founder_address_counts_as_published():
    run = CompanyRun("acme", "acme.example", mx="ok",
                     addresses={"asha+dmarc@acme.example": {"url": "dns:_dmarc.acme.example TXT",
                                                            "retrieved_at": "d", "kind": "dmarc"}})
    by_id = {r["person_id"]: r for r in classify(run, FOUNDERS)}
    assert by_id[1]["level"] == "published"
    assert by_id[2]["level"] == "pattern_supported"
    assert by_id[2]["candidates"][0]["address"] == "ravi@acme.example"


def test_staff_addresses_hint_convention_and_founders_inbox_is_shared():
    run = CompanyRun("acme", "acme.example", mx="ok",
                     addresses={"meera.nair@acme.example": {"url": "u", "retrieved_at": "d"},
                                "founders@acme.example": {"url": "u", "retrieved_at": "d"},
                                "hello@acme.example": {"url": "u", "retrieved_at": "d"}})
    results = classify(run, FOUNDERS)
    assert {r["level"] for r in results} == {"domain_ok"}  # a hint is not evidence about this mailbox
    assert results[0]["hint"] == "first.last"
    assert results[0]["candidates"][0]["address"] == "asha.bose@acme.example"
    assert results[0]["candidates"][0]["pattern"] == "guess"
    assert results[0]["shared_inbox"][0] == "founders@acme.example"


def test_imported_names_are_normalised_only_when_all_one_case():
    from pipeline.import_datasets import person_name
    assert person_name("SAMAY JAIN") == "Samay Jain"
    assert person_name("shubham  sharma") == "Shubham Sharma"
    assert person_name("Aakash N S") == "Aakash N S"
    assert person_name("Vivek McKenzie") == "Vivek McKenzie"


def test_mx_timeouts_are_retried(monkeypatch):
    import pipeline.emails as em

    calls = []

    class _Mx:
        exchange = "aspmx.l.google.com."

    def flaky(name, rtype, lifetime=8):
        calls.append(name)
        if len(calls) < 2:
            raise em.dns.exception.Timeout()
        return [_Mx()]

    monkeypatch.setattr(em.dns.resolver, "resolve", flaky)
    monkeypatch.setattr(em.time, "sleep", lambda s: None)
    assert em.check_mx("acme.example") == ("ok", ["aspmx.l.google.com"])
    assert len(calls) == 2


def test_gravatar_confirmation_upgrades_the_first_registered_candidate():
    from pipeline.emails import confirm_registered, gravatar_url

    run = CompanyRun("acme", "acme.example", mx="ok")
    results = classify(run, FOUNDERS)
    registered = {"asha.bose@acme.example"}  # second-ranked convention for Asha
    assert confirm_registered(results, lambda a: a in registered) == 1
    by_id = {r["person_id"]: r for r in results}
    assert by_id[1]["level"] == "registered"
    top = by_id[1]["candidates"][0]
    assert top["address"] == "asha.bose@acme.example" and top["rank"] == 0
    assert top["evidence"]["registered"] == "gravatar"
    assert [c["rank"] for c in by_id[1]["candidates"]] == list(range(len(by_id[1]["candidates"])))
    assert by_id[2]["level"] == "domain_ok"
    # Hashes, never the address, go to Gravatar.
    assert "asha" not in gravatar_url("asha.bose@acme.example") and "d=404" in gravatar_url("x@y.z")


def test_published_founders_are_not_rechecked():
    from pipeline.emails import confirm_registered

    run = CompanyRun("acme", "acme.example", mx="ok",
                     addresses={"asha@acme.example": {"url": "u", "retrieved_at": "d"}})
    results = classify(run, FOUNDERS)
    seen = []
    confirm_registered(results, lambda a: seen.append(a) or False)
    assert not any(a.startswith("asha") for a in seen)

import json

from scripts.check_email_export import check


def _export(labels: list[str], redacted: str = "a•••@acme.example") -> str:
    return json.dumps({f"p{i}": {"best_label": lab, "redacted": redacted, "summary": {}}
                       for i, lab in enumerate(labels)}, ensure_ascii=False)


def test_redacted_export_with_stable_counts_passes():
    old = _export(["published", "registered", "domain_ok"])
    assert check(old, _export(["published", "registered", "pattern_supported"])) == []


def test_full_address_is_refused():
    old = _export(["published"])
    assert any("unredacted" in p for p in check(old, _export(["published"], redacted="asha@acme.example")))


def test_big_drop_in_evidence_looks_like_an_outage():
    old = _export(["published"] * 6)
    assert any("outage" in p for p in check(old, _export(["published", "domain_ok", "domain_ok",
                                                          "domain_ok", "domain_ok", "domain_ok"])))

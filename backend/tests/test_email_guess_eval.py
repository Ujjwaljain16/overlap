from scripts.email_guess_eval import evaluate, summarise


def test_leave_one_out_uses_cofounder_convention():
    known = [
        {"id": 1, "name": "Asha Bose", "company_id": 7, "best_label": "published", "address": "a.bose@acme.example"},
        {"id": 2, "name": "Ravi Iyer", "company_id": 7, "best_label": "published", "address": "r.iyer@acme.example"},
        {"id": 3, "name": "Meera Rao", "company_id": 8, "best_label": "published", "address": "meera@beta.example"},
    ]
    results = {r["convention"]: r for r in evaluate(known)["results"]}
    asha = [r for r in evaluate(known)["results"] if r["had_cofounder_evidence"]][0]
    # Ravi's f.last address moves f.last to the top when Asha's is hidden.
    assert asha["evidence"] == 1 and asha["prior"] > 1
    assert results["first"]["prior"] == 1 and not results["first"]["had_cofounder_evidence"]
    text = "\n".join(summarise(evaluate(known)["results"], "published"))
    assert "Published founders: 3" in text and "| evidence | 3/3 (100%)" in text

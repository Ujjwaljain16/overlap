import pytest

from app.compose import angles_for, compose
from app.db import connect, init_db
from app.matching import Founder, User, load_founders, rank, score
from pipeline.build import load_curated, seed
from tests.fixtures.personas import PERSONAS


@pytest.fixture(scope="module")
def founders():
    conn = connect(":memory:")
    init_db(conn)
    seed(conn, load_curated())
    return load_founders(conn)


def fake_founder(person_facts=(), company_facts=()):
    def fact(kind, value):
        return {"id": None, "kind": kind, "value": value, "detail": None,
                "sources": [{"url": "https://acme.example/about"}]}
    return Founder(id=1, slug="a-b", name="Asha Bose", role="Co-founder & CTO",
                   company={"id": 1, "slug": "acme", "name": "Acme", "website": "https://acme.example"},
                   facts=[fact(k, v) for k, v in person_facts],
                   company_facts=[fact(k, v) for k, v in company_facts])


def signals(result):
    return {s["key"]: s for s in result["career"] + result["shared"]}


def test_missing_founder_data_is_unknown_not_mismatch():
    user = User(facts=[{"kind": "education", "value": "IIT Delhi"}, {"kind": "employer", "value": "Google"}],
                answers={})
    s = signals(score(user, fake_founder(company_facts=[("product", "Widgets"), ("sector", "ai")])))
    assert s["institution"]["state"] == "unknown"
    assert s["employer"]["state"] == "unknown"
    assert s["hiring"]["state"] == "unknown"


def test_institution_aliases_match():
    user = User(facts=[{"kind": "education", "value": "Indian Institute of Technology Bombay"}], answers={})
    s = signals(score(user, fake_founder(person_facts=[("education", "IIT Bombay")])))
    assert s["institution"]["state"] == "match"


def test_company_hq_is_not_founder_city():
    user = User(facts=[{"kind": "city", "value": "Bengaluru"}], answers={})
    s = signals(score(user, fake_founder(company_facts=[("city", "Bengaluru")])))
    assert s["city"]["state"] == "unknown"


def test_one_user_fact_supports_one_career_signal():
    user = User(facts=[{"kind": "skill", "value": "Kubernetes"}], answers={})
    s = signals(score(user, fake_founder(company_facts=[("domain", "kubernetes"), ("domain", "devops")])))
    assert s["stack"]["state"] == "match"
    assert s["domain"]["state"] == "no_match"


def test_shared_background_is_capped():
    user = User(facts=[{"kind": "education", "value": "IIT Delhi"}, {"kind": "employer", "value": "Google"},
                       {"kind": "interest", "value": "chess"}, {"kind": "city", "value": "Pune"}], answers={})
    f = fake_founder(person_facts=[("education", "IIT Delhi"), ("employer", "Google"), ("interest", "chess"),
                                   ("city", "Pune")])
    assert score(user, f)["shared_background"] == 100


def test_below_career_floor_ranks_after_unless_slider_favours_shared():
    user = User(facts=[{"kind": "education", "value": "IIT Delhi"}], answers={"target_sectors": ["ai"]})
    alum = fake_founder(person_facts=[("education", "IIT Delhi")], company_facts=[("sector", "fintech")])
    relevant = fake_founder(company_facts=[("sector", "ai")])
    relevant.name = "Zed Relevant"
    assert [r["founder"].name for r in rank(user, [alum, relevant], 0.6)] == ["Zed Relevant", "Asha Bose"]
    assert [r["founder"].name for r in rank(user, [alum, relevant], 0.2)] == ["Asha Bose", "Zed Relevant"]


def test_zero_angles_falls_back_to_labelled_company_interest():
    f = fake_founder(company_facts=[("product", "Widgets API for shops"), ("sector", "saas")])
    angles = angles_for(score(User(facts=[], answers={}), f), f)
    assert [a["id"] for a in angles] == ["company"]
    assert "No shared background" in angles[0]["label"]


def test_composer_uses_only_given_facts(founders):
    persona = PERSONAS["student"]
    user = User(facts=persona["facts"], answers=persona["answers"])
    for row in rank(user, founders)[:10]:
        f = row["founder"]
        for angle in angles_for(row, f):
            email = compose(user, f, angle, {"name": persona["name"]})
            assert len(email["body"].split()) <= 120
            for used in email["facts_used"]:
                assert used["sentence"] in email["body"]
                for fact in used["facts"]:
                    assert fact["side"] in ("you", "them")
                    if fact["side"] == "them":
                        assert fact["sources"], "founder-side facts must carry sources"
            others = {p.name.split()[0] for p in founders} - {f.name.split()[0]}
            assert not any(f"Hi {o}," in email["body"] for o in others)


def test_regenerate_varies_wording_not_facts(founders):
    persona = PERSONAS["backend"]
    user = User(facts=persona["facts"], answers=persona["answers"])
    top = rank(user, founders)[0]
    angle = angles_for(top, top["founder"])[0]
    a = compose(user, top["founder"], angle, {"name": "A"}, variant=0)
    b = compose(user, top["founder"], angle, {"name": "A"}, variant=1)
    assert a["body"] != b["body"]
    facts = lambda e: sorted((x["kind"], x["value"]) for u in e["facts_used"] for x in u["facts"])  # noqa: E731
    assert facts(a) == facts(b)


def test_personas_get_different_rankings_and_student_gets_career_matches(founders):
    tops = {}
    for name, p in PERSONAS.items():
        rows = rank(User(facts=p["facts"], answers=p["answers"]), founders)
        tops[name] = {r["founder"].slug for r in rows[:10]}
        if name == "student":
            assert all(r["career_fit"] > 0 for r in rows[:10])
    assert tops["student"] != tops["backend"] != tops["generalist"]
    assert len(tops["backend"] & tops["generalist"]) < 8


def test_project_description_reads_as_a_phrase():
    from app.compose import _describe

    # the lines under a project are joined with " · "; only the project's own line describes it
    assert _describe({"value": "DocChat", "excerpt": "DocChat - retrieval-augmented chatbot over PDFs · "
                      "LangChain, FAISS and an open LLM; answers cite the page"}) == \
        "DocChat, a retrieval-augmented chatbot over PDFs"
    assert _describe({"value": "Splitwise clone", "excerpt": "Splitwise clone - React and FastAPI"}) == \
        "Splitwise clone (React and FastAPI)"
    long = ("Atlas - a distributed job scheduler for batch workloads across many regions with retries, "
            "priorities and quotas")
    assert _describe({"value": "Atlas", "excerpt": long}) == \
        "Atlas, a distributed job scheduler for batch workloads across many regions with retries"
    assert not _describe({"value": "X", "excerpt": "X - " + "word " * 40}).endswith("word")


def test_generic_api_skill_is_not_a_stack_match():
    from app.matching import Founder, User, career_fit

    user = User(facts=[{"id": 1, "kind": "skill", "value": "FastAPI"}], answers={})
    founder = Founder(id=1, slug="f", name="F G", role="CEO", company={"name": "Acme"},
                      company_facts=[{"id": 9, "kind": "domain", "value": "apis", "sources": []}])
    stack = next(s for s in career_fit(user, founder) if s.key == "stack")
    assert stack.state != "match"


def test_headline_and_role_get_the_right_article():
    from app.compose import _headline_article, _indef
    assert _headline_article("final-year CS student at IIT Delhi") == "a final-year CS student at IIT Delhi"
    assert _headline_article("an engineer at Acme") == "an engineer at Acme"
    assert _headline_article("building tools for developers") == "building tools for developers"
    assert (_indef("SDE internship"), _indef("ML role"), _indef("backend intern"), _indef("analyst")) == \
        ("an", "an", "a", "an")

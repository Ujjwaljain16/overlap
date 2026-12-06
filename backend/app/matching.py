"""Two scores kept apart: career fit (is this company relevant to me?) and shared background (do we have
something real in common?). Every signal is match / no_match / unknown, and only specific evidence counts.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field

from app.cv import employer_key, normalise_institution

# Company domain tag -> words in a user's skill/project text that show they've worked on it.
TOPICS: dict[str, tuple[str, ...]] = {
    "llm": ("llm", "gpt", "rag", "retrieval-augmented", "langchain", "llamaindex", "transformer", "prompt",
            "chatbot", "openai", "llama", "nlp", "generative ai", "hugging face", "embeddings"),
    "ai agents": ("agent", "agents", "langgraph", "autogen", "crewai", "tool calling"),
    "ai infrastructure": ("mlops", "model serving", "inference", "gpu", "vllm", "triton", "fine-tuning",
                          "finetuning", "kubeflow"),
    "kubernetes": ("kubernetes", "k8s", "helm", "kubectl"),
    "observability": ("observability", "monitoring", "prometheus", "grafana", "opentelemetry", "tracing",
                      "logging", "metrics"),
    "opentelemetry": ("opentelemetry", "otel"),
    "devops": ("devops", "docker", "terraform", "ci/cd", "github actions", "ansible", "kubernetes", "aws", "gcp"),
    "apis": ("rest api", "api", "apis", "fastapi", "graphql", "express", "grpc", "django rest"),
    "frontend": ("react", "frontend", "front-end", "next.js", "nextjs", "vue", "svelte", "tailwind"),
    "low-code": ("low-code", "low code", "no-code", "drag-and-drop builder"),
    "internal tools": ("internal tool", "admin panel", "dashboard", "back-office"),
    "payments": ("payments", "payment", "upi", "stripe", "razorpay", "payout", "reconciliation"),
    "kyc": ("kyc", "identity verification", "aadhaar"),
    "speech": ("speech", "asr", "tts", "whisper", "speech-to-text", "text-to-speech", "audio"),
    "voice ai": ("voice", "speech-to-text", "text-to-speech", "asr", "tts", "whisper"),
    "indian languages": ("indic", "hindi", "indian languages", "tamil", "kannada", "multilingual"),
    "code generation": ("code generation", "codegen", "copilot", "code assistant"),
    "generative video": ("video", "ffmpeg", "diffusion", "screen recording"),
}
# Tags that name a technology (so a listed skill is direct evidence), as opposed to a problem space.
# "apis" is left out on purpose: almost every company exposes an API and almost every CV lists a web framework,
# so "FastAPI <-> their APIs" said nothing and outranked founders the user genuinely shares a college with.
TECH_TOPICS = {"llm", "kubernetes", "opentelemetry", "frontend", "speech", "observability", "devops",
               "ai infrastructure"}
TAG_LABELS = {"llm": "LLMs", "apis": "APIs", "ai agents": "AI agents", "ai infrastructure": "AI infrastructure",
              "devops": "DevOps", "opentelemetry": "OpenTelemetry", "kyc": "KYC", "voice ai": "voice AI",
              "low-code": "low-code tools", "frontend": "frontend", "kubernetes": "Kubernetes"}


def tag_label(tag: str) -> str:
    return TAG_LABELS.get(tag, tag)


SECTOR_LABELS = {"ai": "AI", "devtools": "developer tools", "saas": "B2B SaaS", "fintech": "fintech"}


def sector_label(sector: str) -> str:
    return SECTOR_LABELS.get(sector, sector)


CAREER_POINTS = {"stack": 30, "domain": 20, "sector": 25, "hiring": 15, "stage": 10}
SHARED_POINTS = {"institution": 50, "employer": 40, "interest": 20, "city": 10}
CAREER_FLOOR = 20
DEFAULT_ALPHA = 0.6


def topics_in(text: str) -> set[str]:
    low = text.lower()
    return {topic for topic, words in TOPICS.items()
            if any(re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", low) for w in words)}


@dataclass
class Signal:
    key: str
    label: str
    max_points: int
    state: str = "unknown"  # match | no_match | unknown
    reason: str = ""
    user_evidence: dict | None = None
    founder_evidence: dict | None = None

    @property
    def points(self) -> int:
        return self.max_points if self.state == "match" else 0

    def as_dict(self) -> dict:
        return {"key": self.key, "label": self.label, "state": self.state, "points": self.points,
                "max_points": self.max_points, "reason": self.reason, "user_evidence": self.user_evidence,
                "founder_evidence": self.founder_evidence}


@dataclass
class User:
    facts: list[dict]
    answers: dict

    def of(self, *kinds: str) -> list[dict]:
        return [f for f in self.facts if f["kind"] in kinds]


@dataclass
class Founder:
    id: int
    slug: str
    name: str
    role: str
    company: dict
    facts: list[dict] = field(default_factory=list)          # person facts, each with "sources"
    company_facts: list[dict] = field(default_factory=list)

    def of(self, *kinds: str) -> list[dict]:
        return [f for f in self.facts if f["kind"] in kinds]

    def company_of(self, *kinds: str) -> list[dict]:
        return [f for f in self.company_facts if f["kind"] in kinds]


def _user_ev(f: dict) -> dict:
    return {"fact_id": f.get("id"), "kind": f["kind"], "value": f["value"], "excerpt": f.get("excerpt")}


def _founder_ev(f: dict) -> dict:
    return {"fact_id": f.get("id"), "kind": f["kind"], "value": f["value"], "detail": f.get("detail"),
            "sources": f.get("sources", [])}


def career_fit(user: User, founder: Founder) -> list[Signal]:
    used: set[int] = set()  # one user fact supports at most one career signal
    domains = founder.company_of("domain")
    tech = [d for d in domains if d["value"] in TECH_TOPICS]

    def first_hit(user_facts: list[dict], company_tags: list[dict]) -> tuple[dict, dict] | None:
        for uf in user_facts:
            if id(uf) in used:
                continue
            found = topics_in(f"{uf['value']} {uf.get('excerpt') or ''}" if uf["kind"] == "project" else uf["value"])
            for tag in company_tags:
                if tag["value"] in found:
                    used.add(id(uf))
                    return uf, tag
        return None

    stack = Signal("stack", "Your skills match their documented stack", CAREER_POINTS["stack"])
    skills = user.of("skill")
    if not tech:
        stack.reason = "Their stack isn't documented in our sources"
    elif not skills:
        stack.reason = "Add skills to your background to use this signal"
    elif hit := first_hit(skills, tech):
        stack.state, stack.user_evidence, stack.founder_evidence = "match", _user_ev(hit[0]), _founder_ev(hit[1])
        stack.reason = f"Your skill {hit[0]['value']} ↔ their work on {tag_label(hit[1]['value'])}"
    else:
        stack.state, stack.reason = "no_match", "None of your listed skills appear in their documented stack"

    domain = Signal("domain", "Your projects relate to their product", CAREER_POINTS["domain"])
    work = user.of("project") + user.of("skill")
    if not domains:
        domain.reason = "Their product area isn't tagged in our sources"
    elif not work:
        domain.reason = "Add projects to your background to use this signal"
    elif hit := first_hit(work, domains):
        domain.state, domain.user_evidence, domain.founder_evidence = "match", _user_ev(hit[0]), _founder_ev(hit[1])
        domain.reason = f"Your {hit[0]['kind']} {hit[0]['value']} ↔ their focus on {tag_label(hit[1]['value'])}"
    else:
        domain.state, domain.reason = "no_match", "Your projects are in a different area from their product"

    sector = Signal("sector", "Sector you're targeting", CAREER_POINTS["sector"])
    wanted = {s.lower() for s in user.answers.get("target_sectors") or []}
    sectors = founder.company_of("sector")
    if not wanted:
        sector.reason = "You haven't picked target sectors"
    elif not sectors:
        sector.reason = "Their sector isn't recorded"
    elif match := next((s for s in sectors if s["value"].lower() in wanted), None):
        sector.state, sector.founder_evidence = "match", _founder_ev(match)
        sector.reason = f"{founder.company['name']} is in {sector_label(match['value'])}, one of your target sectors"
    else:
        sector.state = "no_match"
        sector.reason = f"{founder.company['name']} is in {', '.join(sector_label(s['value']) for s in sectors)}"

    hiring = Signal("hiring", "Hiring for roles like yours", CAREER_POINTS["hiring"])
    signs = founder.company_of("hiring") + founder.company_of("careers")
    if signs:
        hiring.state, hiring.founder_evidence = "match", _founder_ev(signs[0])
        hiring.reason = f"Hiring signal: {signs[0]['value']}"
    else:
        hiring.reason = "No hiring signal found (that doesn't mean they aren't hiring)"

    stage = Signal("stage", "Company stage you prefer", CAREER_POINTS["stage"])
    stages = {s.lower() for s in user.answers.get("stages") or []}
    known = founder.company_of("stage")
    if not stages:
        stage.reason = "You haven't picked a stage preference"
    elif not known:
        stage.reason = "Their stage isn't recorded"
    elif known[0]["value"].lower() in stages:
        stage.state, stage.founder_evidence = "match", _founder_ev(known[0])
        stage.reason = f"{known[0]['value'].title()} stage" + (f" ({known[0]['detail']})" if known[0].get("detail")
                                                               else "")
    else:
        stage.state, stage.reason = "no_match", f"{known[0]['value'].title()} stage"
    return [stack, domain, sector, hiring, stage]


def _same_interest(a: str, b: str) -> bool:
    a, b = a.lower().strip(), b.lower().strip()
    return a == b or (min(len(a), len(b)) >= 4 and (a in b.split() or b in a.split()))


def shared_background(user: User, founder: Founder) -> list[Signal]:
    inst = Signal("institution", "Same institution", SHARED_POINTS["institution"])
    theirs = founder.of("education")
    mine = user.of("education")
    if not theirs:
        inst.reason = "Their education isn't in our sources"
    elif not mine:
        inst.reason = "Add your education to use this signal"
    else:
        pair = next(((u, t) for t in theirs for u in mine
                     if (normalise_institution(t["value"]) or t["value"]) == (normalise_institution(u["value"])
                                                                              or u["value"])), None)
        if pair:
            inst.state, inst.user_evidence, inst.founder_evidence = "match", _user_ev(pair[0]), _founder_ev(pair[1])
            inst.reason = f"You both studied at {pair[1]['value']}"
        else:
            inst.state = "no_match"
            inst.reason = f"They studied at {', '.join(t['value'] for t in theirs)}"

    emp = Signal("employer", "Same past employer", SHARED_POINTS["employer"])
    theirs = founder.of("employer")
    mine = user.of("employer")
    if not theirs:
        emp.reason = "Their past employers aren't in our sources"
    elif not mine:
        emp.reason = "No past employers in your background (fine for students)"
    else:
        pair = next(((u, t) for t in theirs for u in mine if employer_key(u["value"]) == employer_key(t["value"])),
                    None)
        if pair:
            emp.state, emp.user_evidence, emp.founder_evidence = "match", _user_ev(pair[0]), _founder_ev(pair[1])
            emp.reason = f"You both worked at {pair[1]['value']}"
        else:
            emp.state, emp.reason = "no_match", f"They worked at {', '.join(t['value'] for t in theirs)}"

    interest = Signal("interest", "Shared interest or community", SHARED_POINTS["interest"])
    theirs = founder.of("interest", "community")
    mine = user.of("interest") + user.of("education")
    if not theirs:
        interest.reason = "No interests of theirs in our sources"
    elif not mine:
        interest.reason = "Add interests to use this signal"
    else:
        pair = None
        for t in theirs:
            for u in mine:
                same = (normalise_institution(u["value"]) == normalise_institution(t["value"])
                        if t["kind"] == "community" and u["kind"] == "education"
                        else t["kind"] == "interest" and u["kind"] == "interest"
                        and _same_interest(u["value"], t["value"]))
                if same and not (inst.state == "match" and u["kind"] == "education"):
                    pair = (u, t)
                    break
            if pair:
                break
        if pair:
            interest.state = "match"
            interest.user_evidence, interest.founder_evidence = _user_ev(pair[0]), _founder_ev(pair[1])
            interest.reason = (f"You're both part of the {pair[1]['value']} community" if pair[1]["kind"] == "community"
                               else f"You both mention {pair[1]['value']}")
        else:
            interest.state, interest.reason = "no_match", "No overlapping interests found"

    city = Signal("city", "Same city", SHARED_POINTS["city"])
    theirs = founder.of("city")
    mine = user.of("city")
    if not theirs:
        city.reason = "Where they live isn't in our sources (company HQ doesn't count)"
    elif not mine:
        city.reason = "Add your city to use this signal"
    elif pair := next(((u, t) for t in theirs for u in mine if u["value"].lower() == t["value"].lower()), None):
        city.state, city.user_evidence, city.founder_evidence = "match", _user_ev(pair[0]), _founder_ev(pair[1])
        city.reason = f"You're both in {pair[1]['value']}"
    else:
        city.state, city.reason = "no_match", f"They're in {theirs[0]['value']}"
    return [inst, emp, interest, city]


def score(user: User, founder: Founder, alpha: float = DEFAULT_ALPHA) -> dict:
    career = career_fit(user, founder)
    shared = shared_background(user, founder)
    career_score = sum(s.points for s in career)
    shared_score = min(100, sum(s.points for s in shared))
    signals = career + shared
    matched = sorted((s for s in signals if s.state == "match"), key=lambda s: -s.max_points)
    # Shared-background ties read better as a headline, so prefer one when it exists.
    headline = next((s for s in matched if s.key in SHARED_POINTS), matched[0] if matched else None)
    return {
        "career_fit": career_score,
        "shared_background": shared_score,
        "rank_score": round(alpha * career_score + (1 - alpha) * shared_score, 1),
        "below_floor": alpha >= 0.5 and career_score < CAREER_FLOOR,
        "top_reason": headline.reason if headline else "No strong signal yet: see the company details",
        "known_signals": sum(1 for s in signals if s.state != "unknown"),
        "total_signals": len(signals),
        "career": [s.as_dict() for s in career],
        "shared": [s.as_dict() for s in shared],
    }


def rank(user: User, founders: list[Founder], alpha: float = DEFAULT_ALPHA) -> list[dict]:
    rows = [{"founder": f, **score(user, f, alpha)} for f in founders]
    rows.sort(key=lambda r: (r["below_floor"], -r["rank_score"], -r["career_fit"], r["founder"].name))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


# ---------- loading ----------

def _facts_with_sources(conn: sqlite3.Connection, subject_type: str) -> dict[int, list[dict]]:
    rows = conn.execute(
        "SELECT f.id, f.subject_id, f.kind, f.value, f.detail, s.url, s.kind AS skind, s.title, s.retrieved_at "
        "FROM facts f JOIN fact_sources fs ON fs.fact_id = f.id JOIN sources s ON s.id = fs.source_id "
        "WHERE f.subject_type = ? ORDER BY f.id", (subject_type,)).fetchall()
    out: dict[int, dict[int, dict]] = {}
    for r in rows:
        fact = out.setdefault(r["subject_id"], {}).setdefault(
            r["id"], {"id": r["id"], "kind": r["kind"], "value": r["value"], "detail": r["detail"], "sources": []})
        fact["sources"].append({"url": r["url"], "kind": r["skind"], "title": r["title"],
                                "retrieved_at": r["retrieved_at"]})
    return {k: list(v.values()) for k, v in out.items()}


def load_founders(conn: sqlite3.Connection, person_id: int | None = None) -> list[Founder]:
    person_facts = _facts_with_sources(conn, "person")
    company_facts = _facts_with_sources(conn, "company")
    sql = ("SELECT p.id, p.slug, p.name, p.role, c.id AS cid, c.slug AS cslug, c.name AS cname, c.website, "
           "c.why_selected FROM people p JOIN companies c ON c.id = p.company_id")
    args: tuple = ()
    if person_id is not None:
        sql += " WHERE p.id = ?"
        args = (person_id,)
    return [Founder(id=r["id"], slug=r["slug"], name=r["name"], role=r["role"],
                    company={"id": r["cid"], "slug": r["cslug"], "name": r["cname"], "website": r["website"],
                             "why_selected": r["why_selected"]},
                    facts=person_facts.get(r["id"], []), company_facts=company_facts.get(r["cid"], []))
            for r in conn.execute(sql, args).fetchall()]


def load_user(conn: sqlite3.Connection) -> User:
    row = conn.execute("SELECT answers FROM profile WHERE id = 1").fetchone()
    answers = json.loads(row["answers"]) if row else {}
    facts = [dict(r) for r in conn.execute(
        "SELECT id, kind, value, excerpt, section, origin FROM profile_facts WHERE confirmed = 1 ORDER BY id")]
    return User(facts=facts, answers=answers)

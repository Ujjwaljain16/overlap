"""Angles and the deterministic email composer.

An angle is a supported statement with evidence on both sides. The composer builds every sentence from a fact
it was handed (confirmed user facts, sourced founder/company facts), so the "Facts used" panel can show where
each sentence came from. Nothing else goes in.
"""

from __future__ import annotations

import re

from app.matching import Founder, User, tag_label, topics_in

ANGLE_KEYS = ("institution", "employer", "interest", "city", "domain", "stack")


def angles_for(scored: dict, founder: Founder) -> list[dict]:
    signals = {s["key"]: s for s in scored["career"] + scored["shared"]}
    out = []
    for key in ANGLE_KEYS:
        s = signals.get(key)
        if s and s["state"] == "match" and s["founder_evidence"]:
            out.append({"id": key, "kind": "shared" if key in ("institution", "employer", "interest", "city")
                        else "career", "label": s["reason"], "strength": s["max_points"],
                        "user_evidence": s["user_evidence"], "founder_evidence": s["founder_evidence"]})
    out.sort(key=lambda a: -a["strength"])
    product = founder.company_of("product")
    if not out and product:
        out.append({"id": "company", "kind": "company_interest",
                    "label": f"No shared background found: a company-interest email about {founder.company['name']}",
                    "strength": 0, "user_evidence": None, "founder_evidence": _ev(product[0])})
    return out


def _ev(f: dict) -> dict:
    return {"fact_id": f.get("id"), "kind": f["kind"], "value": f["value"], "detail": f.get("detail"),
            "sources": f.get("sources", [])}


COMMON_STARTS = {"open-source", "full-stack", "enterprise", "payments", "launched", "released", "final-year",
                 "student", "software", "backend", "frontend", "group", "web", "mobile", "real-time", "simple",
                 "small", "personal", "cli", "browser", "chrome", "self-hosted"}


def _pick(options: list[str], variant: int) -> str:
    return options[variant % len(options)]


def _with_article(phrase: str) -> str:
    """'AI platform ...' -> 'an AI platform ...'; plural heads ('... APIs for X') get no article."""
    phrase = _lower_first(phrase)
    if re.match(r"(?i)(a|an|the)\s", phrase):
        return phrase
    head = re.split(r" for | that | which | built | to | over | with | using | in | of | across |:|\(",
                    phrase)[0].split()
    last = head[-1] if head else ""
    if last.endswith("s") and not last.endswith("ss"):
        return phrase
    return ("an " if phrase[:1].lower() in "aeiou" else "a ") + phrase


def _describe(project: dict) -> str:
    """'PaperPal' + excerpt 'PaperPal - RAG chatbot over papers ...' -> 'PaperPal, a RAG chatbot over papers ...'"""
    # Only the project's own line: the reader joins the lines under it with " · ".
    excerpt = (project.get("excerpt") or "").split(" · ")[0].strip()
    rest = excerpt[len(project["value"]):] if excerpt.lower().startswith(project["value"].lower()) else ""
    rest = re.split(r"\.\s|;", re.sub(r"^\s*[-–—:|,]\s*", "", rest))[0].strip(" .")
    if not rest:
        return project["value"]
    if TECH_LIST.fullmatch(rest):
        return f"{project['value']} ({rest})"  # "Splitwise clone (React and FastAPI)", not "a React and FastAPI"
    if len(rest) > 90:
        # Shorten at a clause boundary; a phrase cut mid-way reads worse than no description at all.
        cut = max(rest.rfind(sep, 0, 90) for sep in (", ", " with ", " using ", " in ", " (", " - "))
        if cut < 20:
            return project["value"]
        rest = rest[:cut].strip(" ,(-")
    return f"{project['value']}, {_with_article(rest)}"


# A list of tool names ("React and FastAPI", "Go, Redis") rather than a description of what was built.
TECH_LIST = re.compile(r"(?:[A-Z0-9][\w.+#-]*)(?:(?:\s*,\s*|\s+and\s+|\s*/\s*|\s*\+\s*|\s+)(?:[A-Z0-9][\w.+#-]*))*")


def _first_name(name: str) -> str:
    return name.split()[0]


def _indef(phrase: str) -> str:
    """'a' or 'an' by sound: 'an SDE internship', 'an ML role', 'a backend role'."""
    word = phrase.split()[0] if phrase.split() else ""
    if word.isupper() and len(word) > 1:  # acronym, read letter by letter
        return "an" if word[0] in "AEFHILMNORSX" else "a"
    return "an" if word[:1].lower() in "aeio" else "a"


NOUN_HEADS = ("student", "engineer", "developer", "graduate", "intern", "designer", "scientist", "researcher")


def _headline_article(headline: str) -> str:
    """'final-year CS student at X' reads as 'a final-year CS student at X'; leave anything else as written."""
    words = headline.split()
    if not words or words[0].lower() in ("a", "an", "the", "my", "currently", "now"):
        return headline
    if any(w.lower().strip(",") in NOUN_HEADS for w in words[:5]):
        return f"{_indef(headline)} {headline}"
    return headline


def _lower_first(text: str) -> str:
    """Lowercase a leading common word ('Open-source platform'), never a name ('Kubernetes', 'AI', 'Rocket')."""
    first = text.split(" ", 1)[0]
    return text[:1].lower() + text[1:] if first.lower().rstrip(",:") in COMMON_STARTS else text


ANGLE_LINES = {
    "institution": ["Like you, I studied at {v}.", "We're both from {v}, which is partly why I'm writing."],
    "employer": ["I saw you were at {v} before {company}; I worked there too.",
                 "We both spent time at {v}, so I wanted to reach out."],
    "interest": ["I saw you're into {v}; so am I.", "Small thing, but we share an interest in {v}."],
    "community": ["We both have the {v} connection.", "Like you, I'm part of the {v} community."],
    "city": ["I'm also based in {v}.", "I'm in {v} as well."],
    "stack": ["{company} works with {v}, and {u} is one of the tools I use most.",
              "I noticed {company}'s work on {v}; {u} is a big part of what I do."],
    "domain": ["Your focus on {v} caught my eye because I built {u}.",
               "I've been working in the same space as your {v} work: I built {u}."],
    "company": ["I came across {company}, which builds {p}.", "I've been looking at what {company} is building: {p}."],
}
REPEAT_LINES = {
    "institution": ["I saw you studied there too.", "You studied there too, which is partly why I'm writing."],
    "employer": ["I saw you were there too before {company}.", "We overlap there: you were at {v} too."],
}
SUBJECTS = {
    "institution": ["Fellow {v}: {role} at {company}?", "{v} and {company}"],
    "employer": ["Ex-{v} too: {role} at {company}?", "From {v} to {company}"],
    "interest": ["{role} at {company} (and {v})", "{company}: {role}"],
    "community": ["{v} connection: {role} at {company}?", "{v} and {company}"],
    "city": ["{role} at {company}? (also in {v})", "{company}: {role}"],
    # {u} can be a skill or a project, so no verb that only fits one ("Built Kubernetes") and no job title the
    # user may not hold ("Kubernetes engineer").
    "stack": ["{u} and {company}: {role}?", "{role} at {company}: {u} background"],
    "domain": ["{u} and {company}: {role}?", "{company} and my {u} work"],
    "company": ["{role} at {company}?", "Interested in {company}"],
}


def compose(user: User, founder: Founder, angle: dict, profile: dict, variant: int = 0) -> dict:
    """Return {subject, body, facts_used}. facts_used maps each sentence to the facts behind it."""
    company = founder.company["name"]
    roles = user.answers.get("target_roles") or ["engineering internship"]
    role = roles[0]
    name = profile.get("name") or "[your name]"
    used: list[dict] = []

    def say(text: str, facts: list[dict]) -> str:
        used.append({"sentence": text, "facts": facts})
        return text

    def user_fact(f: dict | None) -> list[dict]:
        return [{"side": "you", "kind": f["kind"], "value": f["value"], "excerpt": f.get("excerpt")}] if f else []

    def founder_fact(f: dict | None) -> list[dict]:
        return [{"side": "them", "kind": f["kind"], "value": f["value"], "sources": f.get("sources", [])}] if f else []

    identity = next((f for f in founder.facts if f["kind"] == "identity"), None)
    greeting = say(f"Hi {_first_name(founder.name)},", founder_fact(identity))

    key = angle["id"]
    fe, ue = angle.get("founder_evidence"), angle.get("user_evidence")
    if key == "interest" and fe and fe["kind"] == "community":
        key = "community"

    headline = next((f for f in user.facts if f["kind"] == "headline"), None)
    employer = next((f for f in user.facts if f["kind"] == "employer"), None)
    school = next((f for f in user.facts if f["kind"] == "education"), None)
    # Don't introduce yourself with the same fact the angle is about; the angle line says it.
    if employer and key == "employer":
        employer = None
    if school and key in ("institution", "community"):
        school = None
    if headline:
        intro = say(f"I'm {name}, {_headline_article(_lower_first(headline['value']).rstrip('.'))}.",
                    user_fact(headline))
    elif employer:
        intro = say(f"I'm {name}; most recently I worked at {employer['value']}.", user_fact(employer))
    elif school:
        intro = say(f"I'm {name}, from {school['value']}.", user_fact(school))
    else:
        intro = say(f"I'm {name}.", [])

    product = next(iter(founder.company_of("product")), None)
    v = fe["value"] if fe else ""
    if key in ("stack", "domain"):
        v = tag_label(v)
    fill = {"v": v, "u": ue["value"] if ue else "", "company": company,
            "p": _with_article(product["value"]) if product else company, "role": role}
    if ue and ue["kind"] == "project":
        fill["u"] = _describe(ue)
    lines = ANGLE_LINES[key]
    if fe and key in ("institution", "employer") and fe["value"].lower() in intro.lower():
        lines = REPEAT_LINES[key]
    angle_line = say(_pick(lines, variant).format(**fill), user_fact(ue) + founder_fact(fe))

    why_them = []
    if product and key != "company":
        why_them.append(say(f"{company} is building {_with_article(product['value'])}.", founder_fact(product)))

    fit = []
    exclude = ue["value"] if ue else None
    projects = [f for f in user.facts if f["kind"] == "project" and f["value"] != exclude]
    domains = {d["value"] for d in founder.company_of("domain")}
    projects.sort(key=lambda f: not (topics_in(f"{f['value']} {f.get('excerpt') or ''}") & domains))
    skills = [f for f in user.facts if f["kind"] == "skill" and f["value"] != exclude][:3]
    if projects:
        fit.append(say(f"Recently I built {_describe(projects[0])}.", user_fact(projects[0])))
    elif skills:
        fit.append(say(f"I mostly work with {', '.join(s['value'] for s in skills)}.",
                       [x for s in skills for x in user_fact(s)]))

    ask = say(_pick([f"I'm looking for {role} roles and would love to help at {company}. Would you be open to a "
                     "15-minute call, or could you point me to the right person?",
                     f"Is {company} open to {_indef(role)} {role} hire? If so, I'd be glad to share more or have a "
                     "quick call."],
                    variant), [])

    def render(extra: list[str]) -> str:
        paragraphs = [greeting, f"{intro} {angle_line}", " ".join(why_them + extra + fit), ask, f"Thanks,\n{name}"]
        return "\n\n".join(p for p in paragraphs if p.strip())

    body = render([])
    talking = next(iter(founder.company_of("talking_point")), None)
    if talking:
        point = re.sub(r"\s*\((?:[A-Z][a-z]{2} )?\d{4}\)\s*$", "", talking["value"]).rstrip(".")  # drop "(Nov 2026)"
        line = f"I also saw that {_lower_first(point)}."
        if len(render([line]).split()) <= 110:  # short emails get read; the talking point is optional
            body = render([say(line, founder_fact(talking))])
    subject = _pick(SUBJECTS[key], variant).format(**fill)
    return {"subject": subject[:1].upper() + subject[1:], "body": body, "facts_used": used}

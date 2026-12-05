"""CV/profile text -> facts with the excerpt each came from.

Rule-based on purpose: every fact must point at a line the user can see, and a fact we can't point at is
not produced. Missing sections are left to the background questions instead of being guessed.
"""

from __future__ import annotations

import io
import re

from pypdf import PdfReader

MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 6
MAX_CHARS = 60_000
MIN_TEXT = 150  # below this a PDF is almost certainly scanned images


class CVError(ValueError):
    pass


def pdf_to_text(data: bytes) -> str:
    if len(data) > MAX_BYTES:
        raise CVError("The file is larger than 5 MB.")
    if not data.startswith(b"%PDF"):
        raise CVError("That doesn't look like a PDF.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if len(reader.pages) > MAX_PAGES:
            raise CVError(f"The PDF has {len(reader.pages)} pages; a CV should be at most {MAX_PAGES}.")
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except CVError:
        raise
    except Exception as exc:  # pypdf raises many types on damaged files; all mean "unreadable"
        raise CVError("We couldn't read this PDF. It may be damaged; try exporting it again.") from exc
    return text[:MAX_CHARS]


# ---------- normalisation shared with matching ----------

IIT_CITIES = ("bombay", "delhi", "madras", "kanpur", "kharagpur", "roorkee", "guwahati", "hyderabad", "bhu",
              "indore", "mandi", "ropar", "patna", "gandhinagar", "jodhpur", "dhanbad", "tirupati", "palakkad",
              "dharwad", "bhilai", "goa", "jammu")
IIT_SHORT = {"iitb": "bombay", "iitd": "delhi", "iitm": "madras", "iitk": "kanpur", "iitkgp": "kharagpur",
             "iitr": "roorkee", "iitg": "guwahati", "iith": "hyderabad"}
INSTITUTION_ALIASES = {
    "bits pilani": "BITS Pilani", "birla institute of technology and science": "BITS Pilani",
    "iiit hyderabad": "IIIT Hyderabad", "international institute of information technology, hyderabad":
    "IIIT Hyderabad", "iiit bangalore": "IIIT Bangalore", "iisc": "IISc Bangalore",
    "indian institute of science": "IISc Bangalore", "nit trichy": "NIT Trichy", "nit tiruchirappalli": "NIT Trichy",
    "nit surathkal": "NIT Surathkal", "nitk": "NIT Surathkal", "dtu": "Delhi Technological University",
    "delhi technological university": "Delhi Technological University", "nsut": "NSUT",
    "uc berkeley": "UC Berkeley", "university of california, berkeley": "UC Berkeley",
    "stanford": "Stanford University", "carnegie mellon": "Carnegie Mellon University",
    "vit vellore": "VIT Vellore", "manipal": "Manipal Institute of Technology",
}
GENERIC_INSTITUTION = re.compile(
    r"([A-Z][\w.&'-]*(?:\s+(?:of|and|&|for)?\s*[A-Z][\w.&'-]*)*\s+"
    r"(?:University|Institute of Technology|Institute|College|School of [A-Z]\w+)"
    r"(?:\s+of\s+[A-Z][\w.&'-]*(?:\s+[A-Z][\w.&'-]*)*)?)")


def normalise_institution(text: str) -> str | None:
    low = text.lower()
    m = re.search(r"\b(?:iit|indian institute of technology)[\s,\-()]*(" + "|".join(IIT_CITIES) + r")\b", low)
    if m:
        return "IIT " + ("BHU" if m.group(1) == "bhu" else m.group(1).title())
    m = re.search(r"\b(" + "|".join(IIT_SHORT) + r")\b", low.replace("-", ""))
    if m:
        return "IIT " + IIT_SHORT[m.group(1)].title()
    for alias, canonical in INSTITUTION_ALIASES.items():
        if re.search(r"\b" + re.escape(alias) + r"\b", low):
            return canonical
    m = GENERIC_INSTITUTION.search(text)
    return m.group(1).strip() if m else None


COMPANY_NOISE = re.compile(r"\b(pvt|private|ltd|limited|inc|llc|technologies|technology|labs|software|india|corp|"
                           r"corporation|co)\b\.?", re.I)
EMPLOYER_ALIASES = {"facebook": "meta", "1mg": "tata 1mg", "google deepmind": "google", "aws": "amazon"}


def employer_key(name: str) -> str:
    key = re.sub(r"\s+", " ", COMPANY_NOISE.sub("", name.lower())).strip(" .,-")
    return EMPLOYER_ALIASES.get(key, key)


# ---------- section detection ----------

SECTIONS = {
    "education": ("education", "academics", "academic background", "academic details", "qualifications"),
    "experience": ("experience", "work experience", "professional experience", "employment", "work history",
                   "internships", "internship experience", "internship"),
    "projects": ("projects", "personal projects", "academic projects", "key projects", "side projects"),
    "skills": ("skills", "technical skills", "tech stack", "technologies", "core competencies", "tools"),
    "interests": ("interests", "hobbies", "hobbies and interests", "extracurricular", "extracurriculars",
                  "activities", "extra-curricular activities"),
}
HEADER_LOOKUP = {name: section for section, names in SECTIONS.items() for name in names}
BULLET = re.compile(r"^\s*[•\-*·▪●◦–]\s*")


def split_sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        key = re.sub(r"[:\s]+$", "", line).lower()
        if len(key.split()) <= 4 and key in HEADER_LOOKUP:
            current = HEADER_LOOKUP[key]
            out.setdefault(current, [])
            continue
        out.setdefault(current, []).append(line)
    return out


# ---------- extractors ----------

MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
DATE_RANGE = re.compile(rf"\(?\s*(?:{MONTH}\s*)?(?:19|20)\d\d\s*(?:[-–—to]+\s*(?:(?:{MONTH}\s*)?(?:19|20)\d\d|present|"
                        rf"current|now))?\s*\)?", re.I)
ROLE_WORDS = re.compile(r"\b(engineer|developer|intern|sde|analyst|manager|scientist|lead|consultant|designer|"
                        r"founder|co-founder|researcher|associate|architect|programmer|trainee|fellow|"
                        r"assistant|head|director|specialist)\b", re.I)
LOCATION_WORDS = re.compile(r"^(remote|hybrid|on-?site|bengaluru|bangalore|mumbai|delhi|new delhi|gurugram|gurgaon|"
                            r"noida|pune|hyderabad|chennai|kolkata|india|usa|singapore|london|san francisco)$", re.I)
PARTS = re.compile(r"\s+(?:at|@)\s+|\s*[|–—]\s*|\s+-\s+|,\s*")


def _strip_dates(line: str) -> str:
    return DATE_RANGE.sub(" ", line).strip(" ,|–—-")


def _company_part(line: str) -> tuple[str | None, bool]:
    """Return (company, has_role) for an experience header line."""
    parts = [p.strip() for p in PARTS.split(_strip_dates(line)) if p and p.strip()]
    has_role = any(ROLE_WORDS.search(p) for p in parts)
    for p in parts:
        if not ROLE_WORDS.search(p) and not LOCATION_WORDS.match(p) and len(p) <= 60 and re.search(r"[A-Za-z]", p):
            return p, has_role
    return None, has_role


def extract_employers(lines: list[str]) -> list[dict]:
    facts = []
    headers = [ln for ln in lines if not BULLET.match(ln)]
    i = 0
    while i < len(headers):
        line = headers[i]
        company, has_role = _company_part(line)
        has_date = bool(DATE_RANGE.search(line))
        if company and (has_role or has_date):
            facts.append({"kind": "employer", "value": company, "excerpt": line, "section": "experience"})
        elif has_role and not company and i + 1 < len(headers):
            nxt = headers[i + 1]
            company, _ = _company_part(nxt)
            if company:
                facts.append({"kind": "employer", "value": company, "excerpt": f"{line} / {nxt}",
                              "section": "experience"})
                i += 1
        i += 1
    return facts


def extract_education(lines: list[str], section: str = "education") -> list[dict]:
    facts = []
    for idx, line in enumerate(lines):
        inst = normalise_institution(line)
        if inst:
            nxt = lines[idx + 1] if idx + 1 < len(lines) and not normalise_institution(lines[idx + 1]) else ""
            excerpt = f"{line} {nxt}".strip() if nxt and len(nxt) < 120 else line
            facts.append({"kind": "education", "value": inst, "excerpt": excerpt, "section": section})
    return facts


def _split_list(lines: list[str]) -> list[tuple[str, str]]:
    items = []
    for line in lines:
        body = BULLET.sub("", line)
        body = body.split(":", 1)[1] if re.match(r"^[\w /&+-]{2,30}:", body) else body
        for token in re.split(r"[,;|•/]|\s{2,}", body):
            token = token.strip(" .")
            if 1 <= len(token) <= 40 and len(token.split()) <= 4:
                items.append((token, line))
    return items


def extract_projects(lines: list[str]) -> list[dict]:
    facts: list[dict] = []
    current: dict | None = None
    for line in lines:
        if BULLET.match(line) and current is not None:
            current["excerpt"] = (current["excerpt"] + " " + BULLET.sub("", line))[:300]
            continue
        title = re.split(r"\s+[–—|-]\s+|:\s", _strip_dates(BULLET.sub("", line)), maxsplit=1)[0].strip()
        if not title or len(title) > 80:
            if current is not None:
                current["excerpt"] = (current["excerpt"] + " " + line)[:300]
            continue
        current = {"kind": "project", "value": title, "excerpt": line, "section": "projects"}
        facts.append(current)
    return facts


def extract_facts(text: str) -> dict:
    sections = split_sections(text)
    facts: list[dict] = []
    if "education" in sections:
        facts += extract_education(sections["education"])
    else:
        # No heading: only accept an institution named on its own line near the top.
        facts += extract_education(sections.get("header", [])[:15], section="header")
    facts += extract_employers(sections.get("experience", []))
    facts += extract_projects(sections.get("projects", []))
    facts += [{"kind": "skill", "value": v, "excerpt": ex, "section": "skills"}
              for v, ex in _split_list(sections.get("skills", []))]
    facts += [{"kind": "interest", "value": v, "excerpt": ex, "section": "interests"}
              for v, ex in _split_list(sections.get("interests", []))]
    seen, unique = set(), []
    for f in facts:
        key = (f["kind"], f["value"].lower())
        if key not in seen:
            seen.add(key)
            unique.append(f)
    found = sorted(s for s in sections if s != "header")
    missing = [s for s in SECTIONS if s not in sections]
    return {"facts": unique, "sections_found": found, "sections_missing": missing,
            "scanned": len(text.strip()) < MIN_TEXT}

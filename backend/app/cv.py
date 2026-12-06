"""CV/profile text -> facts with the excerpt each came from.

Rule-based on purpose: every fact must point at a line the user can see, and a fact we can't point at is
not produced. Missing sections are left to the background questions instead of being guessed.
"""

from __future__ import annotations

import io
import re
import zipfile
from html import unescape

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
    m = re.search(r"\b(nit|iiit|iim|national institute of technology|indian institute of management)"
                  r"[\s,\-]+([a-z]+)", low)
    if m and m.group(2) not in ("of", "in", "and", "the"):
        short = {"national institute of technology": "nit", "indian institute of management": "iim"}.get(
            m.group(1), m.group(1))
        city = NIT_CITY.get(m.group(2), m.group(2))
        return f"{short.upper()} {city.title()}"
    m = GENERIC_INSTITUTION.search(text)
    return m.group(1).strip() if m else None


NIT_CITY = {"karnataka": "surathkal", "nitk": "surathkal", "tiruchirappalli": "trichy", "trichy": "trichy",
            "kozhikode": "calicut", "bangalore": "bangalore", "bengaluru": "bangalore"}

COMPANY_NOISE = re.compile(r"\b(pvt|private|ltd|limited|inc|llc|technologies|technology|labs|software|india|corp|"
                           r"corporation|co)\b\.?", re.I)
EMPLOYER_ALIASES = {"facebook": "meta", "1mg": "tata 1mg", "google deepmind": "google", "aws": "amazon"}


def employer_key(name: str) -> str:
    key = re.sub(r"\s+", " ", COMPANY_NOISE.sub("", name.lower())).strip(" .,-")
    return EMPLOYER_ALIASES.get(key, key)


# ---------- section detection ----------

def docx_to_text(data: bytes) -> str:
    """Paragraph text from a .docx (a zip of XML), without another dependency."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > 20 * MAX_BYTES:  # a zip bomb, not a CV
                raise CVError("That Word file is too large to read.")
            xml = z.read(info).decode("utf-8", errors="replace")
    except (zipfile.BadZipFile, KeyError) as exc:
        raise CVError("We couldn't read this Word file. Try saving it again as .docx or PDF.") from exc
    paragraphs = []
    for para in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        para = re.sub(r"<w:tab/>|<w:br/>", " ", para)
        paragraphs.append(unescape("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", para))))
    return "\n".join(paragraphs)[:MAX_CHARS]


def document_to_text(data: bytes, filename: str = "") -> str:
    """PDF, Word (.docx) or plain text, picked by content rather than by the file name."""
    if len(data) > MAX_BYTES:
        raise CVError("The file is larger than 5 MB.")
    name = filename.lower()
    if data.startswith(b"%PDF"):
        return pdf_to_text(data)
    if data.startswith(b"PK"):
        return docx_to_text(data)
    if data.startswith(bytes.fromhex("d0cf11e0")) or name.endswith(".doc"):
        raise CVError("Old .doc files aren't supported. Save it as .docx or PDF and upload again.")
    if name.endswith((".txt", ".md")):
        try:
            return data.decode("utf-8")[:MAX_CHARS]
        except UnicodeDecodeError:
            return data.decode("latin-1")[:MAX_CHARS]
    raise CVError("Upload a PDF, a Word file (.docx) or a .txt file.")


SECTIONS = {
    "education": ("education", "academics", "academic background", "academic details", "qualifications",
                  "academic qualifications", "educational qualifications", "education details"),
    "experience": ("experience", "work experience", "professional experience", "employment", "work history",
                   "internships", "internship experience", "internship", "research experience",
                   "industry experience", "employment history", "career history", "professional background",
                   "relevant experience", "experience and internships", "work"),
    "projects": ("projects", "personal projects", "academic projects", "key projects", "side projects",
                 "selected projects", "research", "research projects", "open source", "open source contributions",
                 "notable projects", "technical projects"),
    "skills": ("skills", "technical skills", "tech stack", "technologies", "core competencies", "tools",
               "skill set", "skillset", "skills and tools", "technical expertise", "key skills", "expertise",
               "tools and technologies", "programming skills", "frameworks"),
    "interests": ("interests", "hobbies", "hobbies and interests", "extracurricular", "extracurriculars",
                  "activities", "extra-curricular activities", "extracurricular activities", "personal interests",
                  "other interests", "interests and hobbies"),
}
# Headings we recognise so their lines don't leak into the section above, but don't extract from.
IGNORED = ("summary", "profile", "objective", "about", "about me", "career objective", "professional summary",
           "certifications", "certificates", "certification", "courses", "coursework", "relevant coursework",
           "achievements", "awards", "honours", "honors", "awards and achievements", "accomplishments",
           "publications", "papers", "patents", "positions of responsibility", "leadership", "volunteering",
           "volunteer experience", "languages", "references", "contact", "contact information", "declaration",
           "teaching", "teaching experience", "talks", "conferences", "scholarships", "personal details",
           "personal information", "links", "training", "trainings", "workshops")
HEADER_LOOKUP = {name: section for section, names in SECTIONS.items() for name in names}
HEADER_LOOKUP.update({name: "ignored" for name in IGNORED})
BULLET = re.compile(r"^\s*[•\-*·▪●◦–►➢✓]\s*")
DECORATION = re.compile(r"^[\s\d.)(IVX]*[.)]\s+|^[\s#=_*~|►▪●•\-–—:]+|[\s#=_*~|►▪●•\-–—:]+$")


def _heading_key(line: str) -> str:
    text = DECORATION.sub("", line.strip())
    text = DECORATION.sub("", text)
    words = re.split(r"\s{2,}", text)
    if all(re.fullmatch(r"(?:\S )+\S", w) for w in words):  # "E D U C A T I O N" from letter-spaced headings
        text = " ".join(w.replace(" ", "") for w in words)
    return re.sub(r"\s+", " ", text.lower().replace("&", "and")).strip(" :")


def heading_of(line: str) -> str | None:
    """The section a heading line starts ('experience', 'ignored', ...), or None if it isn't a heading."""
    key = _heading_key(line)
    if not key or len(key.split()) > 5:
        return None
    if key in HEADER_LOOKUP:
        return HEADER_LOOKUP[key]
    # "Education and Certifications", "Work Experience / Internships": the first part we know decides.
    parts = [p.strip() for p in re.split(r"\s+and\s+|/|,", key) if p.strip()]
    known = [HEADER_LOOKUP.get(p) for p in parts]
    if len(parts) > 1 and all(known):
        return next((k for k in known if k != "ignored"), "ignored")
    return None


INLINE_HEADING = re.compile(r"^\s*([A-Za-z][A-Za-z &/-]{2,40}?)\s*:\s*(\S.*)$")


def split_sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        section = heading_of(line)
        if section:
            current = section
            out.setdefault(current, [])
            continue
        inline = INLINE_HEADING.match(line)
        if inline:
            # "Skills: Python, React" starts a section on the same line. Sub-labels such as "Languages:" or
            # "Tools:" map to Skills or to an ignored heading, so they keep the current section.
            section = HEADER_LOOKUP.get(_heading_key(inline.group(1)))
            if section and section != "ignored":
                current = section
        out.setdefault(current, []).append(line)
    out.pop("ignored", None)
    return out


# ---------- extractors ----------

MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_WHEN = rf"(?:(?:{MONTH}|summer|winter|spring|fall|autumn)\s*'?|(?:0?[1-9]|1[0-2])\s*[/.-]\s*)?(?:19|20)\d\d"
DATE_RANGE = re.compile(rf"\(?\s*{_WHEN}\s*(?:(?:[-–—]|to)+\s*(?:{_WHEN}|present|current|now|till date|ongoing))?"
                        rf"\s*\)?", re.I)
DURATION = re.compile(r"[·•]?\s*\d+\s*(?:yrs?|years?|mos?|months?)\b(?:\s*\d+\s*(?:mos?|months?)\b)?", re.I)
ROLE_WORDS = re.compile(r"\b(engineer|developer|intern|sde|analyst|manager|scientist|lead|consultant|designer|"
                        r"founder|co-founder|researcher|associate|architect|programmer|trainee|fellow|"
                        r"assistant|head|director|specialist)\b", re.I)
LOCATION_WORDS = re.compile(
    r"^(remote|hybrid|on-?site|bengaluru|bangalore|mumbai|delhi|new delhi|gurugram|gurgaon|noida|pune|hyderabad|"
    r"chennai|kolkata|ahmedabad|jaipur|kochi|chandigarh|indore|india|usa|us|uk|singapore|london|san francisco|"
    r"new york|seattle|dubai|berlin|toronto|karnataka|tamil nadu|maharashtra|telangana|kerala|west bengal|"
    r"uttar pradesh|haryana|gujarat|rajasthan|delhi ncr|ncr|california|united states|united kingdom)$", re.I)
PARTS = re.compile(r"\s+(?:at|@)\s+|\s*[|–—]\s*|\s+-\s+|,\s*")


def _strip_dates(line: str) -> str:
    return DURATION.sub(" ", DATE_RANGE.sub(" ", line)).strip(" ,|–—-·•()")


SENTENCE_START = re.compile(r"^(?:built|developed|implemented|designed|created|used|using|worked|led|wrote|"
                            r"deployed|achieved|improved|reduced|increased|integrated|trained|managed|owned|"
                            r"collaborated|responsible|a|an|the|this|it|my|we|i)\b", re.I)


def _is_sentence(line: str) -> bool:
    body = BULLET.sub("", line).strip()
    return bool(SENTENCE_START.match(body)) or (body.endswith(".") and len(body.split()) > 4) \
        or len(body.split()) > 14


def _is_location(text: str) -> bool:
    parts = [p.strip() for p in re.split(r",|·", text) if p.strip()]
    return bool(parts) and all(LOCATION_WORDS.match(p) for p in parts)


def _company_part(line: str) -> tuple[str | None, bool]:
    """Return (company, has_role) for an experience header line."""
    parts = [p.strip() for p in PARTS.split(_strip_dates(line)) if p and p.strip()]
    has_role = any(ROLE_WORDS.search(p) for p in parts)
    for p in parts:
        p = re.sub(r"\s*\(.*$", "", p).strip()  # "Apache Superset (75k+ GitHub stars)" -> "Apache Superset"
        if p and not ROLE_WORDS.search(p) and not _is_location(p) and len(p) <= 60 and re.search(r"[A-Za-z]", p):
            return p, has_role
    return None, has_role


def extract_employers(lines: list[str]) -> list[dict]:
    """Handles 'Role at Company (dates)', 'Company | Role | dates', and role and company on separate lines
    in either order (including LinkedIn's role / company / dates / location blocks)."""
    facts = []
    headers = [ln for ln in lines if not BULLET.match(ln) and not _is_sentence(ln)]
    used: set[int] = set()

    def company_line(i: int) -> str | None:
        if i < 0 or i >= len(headers) or i in used:
            return None
        line = headers[i]
        company, has_role = _company_part(line)
        if has_role or not company or _is_location(_strip_dates(line)):
            return None
        return company

    for i, line in enumerate(headers):
        if i in used:
            continue
        company, has_role = _company_part(line)
        has_date = bool(DATE_RANGE.search(line))
        if company and (has_role or has_date):
            facts.append({"kind": "employer", "value": company, "excerpt": line, "section": "experience"})
            used.add(i)
        elif has_role and not company:
            for j in (i - 1, i + 1):
                found = company_line(j)
                if found:
                    first, second = sorted((i, j))
                    facts.append({"kind": "employer", "value": found,
                                  "excerpt": f"{headers[first]} / {headers[second]}", "section": "experience"})
                    used.update((i, j))
                    break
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


SKILL_LABEL = re.compile(r"^(?:programming languages|languages|frontend|backend|databases?|systems|cloud\s*&\s*devops|"
                         r"devops|ai\s*(?:&|and)\s*[a-z]+|ai/ml|security|testing|tools|frameworks|libraries|"
                         r"others?|misc)\s+(?=\S)", re.I)
SHORT_PAIR = re.compile(r"\b([A-Z]{1,3})/([A-Z]{1,3})\b")  # CI/CD, UI/UX, AI/ML stay one skill


def _split_list(lines: list[str]) -> list[tuple[str, str]]:
    items = []
    labelled = sum(1 for ln in lines if "," in ln and SKILL_LABEL.match(BULLET.sub("", ln)))
    for line in lines:
        body = BULLET.sub("", line)
        body = body.split(":", 1)[1] if re.match(r"^[\w /&+-]{2,30}:", body) else body
        # "Languages Python, TypeScript": a category label whose colon or bold styling was lost in PDF extraction.
        # Only trusted when several lines share that layout, so a lone "Systems Design, ..." keeps its first word.
        if labelled >= 2 and "," in body:
            body = SKILL_LABEL.sub("", body.strip(), count=1)
        body = SHORT_PAIR.sub("\\1\u2044\\2", body)
        for token in re.split(r"[,;|•·/]|\s{2,}", body):
            token = token.replace("\u2044", "/").strip(" .")
            if 1 <= len(token) <= 40 and len(token.split()) <= 4:
                items.append((token, line))
    return items


def _is_continuation(line: str) -> bool:
    """A wrapped bullet ("unique indexes.", "and crash recovery.") or a detail line ("Tech: Python, Flask")."""
    body = line.strip()
    return bool(re.match(r"^[a-z0-9]", body)) or body.endswith((".", ",")) \
        or bool(re.match(r"^[A-Za-z][\w &/+-]{1,24}:\s", body))


def extract_projects(lines: list[str]) -> list[dict]:
    facts: list[dict] = []
    current: dict | None = None
    for line in lines:
        if current is not None and (BULLET.match(line) or _is_sentence(line) or _is_continuation(line)):
            current["excerpt"] = (current["excerpt"] + " · " + BULLET.sub("", line))[:300]
            continue
        title = re.split(r"\s+[–—|-]\s+|:\s", _strip_dates(BULLET.sub("", line)), maxsplit=1)[0].strip()
        if not title or len(title) > 80:
            if current is not None:
                current["excerpt"] = (current["excerpt"] + " · " + line)[:300]
            continue
        current = {"kind": "project", "value": title, "excerpt": line, "section": "projects"}
        facts.append(current)
    return facts


EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}", re.I)
NAME_LINE = re.compile(r"^[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){1,3}$")
NOT_A_NAME = re.compile(r"\b(resume|résumé|curriculum|vitae|cv|profile|contact)\b", re.I)
CITIES = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
          "delhi": "Delhi", "new delhi": "New Delhi", "gurugram": "Gurugram", "gurgaon": "Gurugram",
          "noida": "Noida", "pune": "Pune", "hyderabad": "Hyderabad", "chennai": "Chennai",
          "kolkata": "Kolkata", "ahmedabad": "Ahmedabad", "jaipur": "Jaipur", "kochi": "Kochi",
          "chandigarh": "Chandigarh", "indore": "Indore"}


def extract_contact(header: list[str], text: str) -> dict:
    """Name, email and city as written at the top of the CV, to prefill the form. Empty when unsure."""
    name = next((line for line in header[:3] if NAME_LINE.match(line) and not NOT_A_NAME.search(line)), "")
    if name.isupper():
        name = name.title()
    email = EMAIL.search("\n".join(header)) or EMAIL.search(text)
    city = ""
    for line in header[:8]:
        for part in re.split(r"[|•·,;/]", line):
            if part.strip().lower() in CITIES:
                city = CITIES[part.strip().lower()]
                break
        if city:
            break
    return {"name": name, "email": email.group(0) if email else "", "city": city}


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
    return {"facts": unique, "suggested": extract_contact(sections.get("header", []), text),
            "sections_found": found, "sections_missing": missing,
            "scanned": len(text.strip()) < MIN_TEXT}

import pytest

from app.cv import CVError, employer_key, extract_facts, normalise_institution, pdf_to_text
from tests.fixtures.make_cvs import build_all


@pytest.fixture(scope="module")
def cvs(tmp_path_factory):
    return build_all(tmp_path_factory.mktemp("cvs"))


def facts_of(path, kind):
    result = extract_facts(pdf_to_text(path.read_bytes()))
    return {f["value"] for f in result["facts"] if f["kind"] == kind}, result


def test_single_column(cvs):
    employers, result = facts_of(cvs["single_column"], "employer")
    assert employers == {"Razorpay"}
    values = {(f["kind"], f["value"]) for f in result["facts"]}
    assert ("education", "IIT Delhi") in values
    assert ("project", "DocChat") in values
    assert {("skill", "FastAPI"), ("interest", "Badminton")} <= values
    assert all(f["excerpt"] for f in result["facts"]), "every fact must carry the line it came from"


def test_two_column(cvs):
    employers, result = facts_of(cvs["two_column"], "employer")
    assert employers == {"Shadowfax"}
    assert ("education", "IIT Madras") in {(f["kind"], f["value"]) for f in result["facts"]}


def test_student_gets_no_invented_employer(cvs):
    employers, result = facts_of(cvs["student_no_work"], "employer")
    assert employers == set()
    assert "experience" in result["sections_missing"]
    assert {"VoiceNotes", "Hostel mess menu bot"} <= {f["value"] for f in result["facts"] if f["kind"] == "project"}


def test_experienced_three_employers_in_three_layouts(cvs):
    employers, _ = facts_of(cvs["experienced"], "employer")
    assert employers == {"Atlassian", "Microsoft", "Flipkart"}


def test_scanned_pdf_is_flagged_not_guessed(cvs):
    result = extract_facts(pdf_to_text(cvs["scanned"].read_bytes()))
    assert result["scanned"] and result["facts"] == []


def test_malformed_and_non_pdf_raise_clear_errors(cvs):
    with pytest.raises(CVError):
        pdf_to_text(cvs["malformed"].read_bytes())
    with pytest.raises(CVError, match="doesn't look like a PDF"):
        pdf_to_text(b"hello")
    with pytest.raises(CVError, match="5 MB"):
        pdf_to_text(b"%PDF" + b"0" * (5 * 1024 * 1024))


@pytest.mark.parametrize("text,expected", [
    ("IIT-B", "IIT Bombay"), ("Indian Institute of Technology, Madras", "IIT Madras"), ("IITKGP", "IIT Kharagpur"),
    ("B.E., BITS Pilani", "BITS Pilani"), ("University of California, Berkeley", "UC Berkeley"),
    ("Studied at Pune Institute of Computer Technology", "Pune Institute of Computer Technology"),
])
def test_institution_aliases(text, expected):
    assert normalise_institution(text) == expected


def test_employer_key_ignores_suffixes_and_aliases():
    assert employer_key("Razorpay Software Pvt. Ltd.") == employer_key("Razorpay")
    assert employer_key("Facebook") == employer_key("Meta")


@pytest.mark.parametrize("name", list(__import__("tests.fixtures.cv_texts", fromlist=["CASES"]).CASES))
def test_real_world_layouts(name):
    from tests.fixtures.cv_texts import CASES
    text, must_have, must_not = CASES[name]
    result = extract_facts(text)
    got = {(f["kind"], f["value"]) for f in result["facts"]}
    assert must_have <= got, f"missing {must_have - got}; got {sorted(got)}"
    values = {f["value"] for f in result["facts"]}
    assert not (must_not & values), f"should not extract {must_not & values}"
    assert all(f["excerpt"] for f in result["facts"])


def make_docx(paragraphs):
    import io
    import zipfile
    from xml.sax.saxutils import escape
    body = "".join(f'<w:p><w:r><w:t xml:space="preserve">{escape(p)}</w:t></w:r></w:p>' for p in paragraphs)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", f'<w:document xmlns:w="w"><w:body>{body}</w:body></w:document>')
    return buf.getvalue()


def test_word_and_text_files_are_read():
    from app.cv import document_to_text
    from tests.fixtures.cv_texts import COMPANY_FIRST
    docx = make_docx(COMPANY_FIRST.splitlines())
    for data, name in ((docx, "cv.docx"), (COMPANY_FIRST.encode(), "cv.txt")):
        got = {(f["kind"], f["value"]) for f in extract_facts(document_to_text(data, name))["facts"]}
        assert {("employer", "Razorpay"), ("education", "BITS Pilani")} <= got, name


def test_unsupported_files_get_a_clear_message():
    from app.cv import document_to_text
    with pytest.raises(CVError, match=r"\.doc files"):
        document_to_text(b"\xd0\xcf\x11\xe0rest", "cv.doc")
    with pytest.raises(CVError, match="PDF, a Word file"):
        document_to_text(b"\x89PNG....", "photo.png")
    with pytest.raises(CVError, match="Word file"):
        document_to_text(b"PK\x03\x04garbage", "cv.docx")


def test_contact_details_come_from_the_cv_header(cvs):
    _, result = facts_of(cvs["single_column"], "employer")
    assert result["suggested"] == {"name": "Asha Verma", "email": "asha.verma@example.com", "city": "Bengaluru"}


@pytest.mark.parametrize("header, expected", [
    ("PRIYA NAIR\npriya@example.com • +91 98765 43210 • Bangalore, India",
     {"name": "Priya Nair", "email": "priya@example.com", "city": "Bengaluru"}),
    ("Rohan K. Das\nGurgaon | linkedin.com/in/rohan | rohan.das@example.org",
     {"name": "Rohan K. Das", "email": "rohan.das@example.org", "city": "Gurugram"}),
    # Nothing that looks like a name, no email, a country rather than a city: suggest nothing.
    ("Curriculum Vitae\nIndia | Remote", {"name": "", "email": "", "city": ""}),
])
def test_contact_details_are_only_what_the_header_says(header, expected):
    assert extract_facts(header + "\nEducation\nIIT Delhi, B.Tech 2020 - 2024\n")["suggested"] == expected


ONE_COLUMN_PDF_TEXT = """RIYA MENON
+91-90000 00000 | riya@example.edu | LinkedIn | GitHub
Experience
Apache Airflow (40k+ GitHub stars) Jan 2026 – Present
Open Source Contributor Remote
• Fixed a scheduler race that dropped retries for tasks with long-running sensors and added regression
coverage for the retry path.
Projects
Ledgerly
Tech: Python, FastAPI, PostgreSQL, Redis
• Built a double-entry bookkeeping API with idempotent writes, partitioned journal tables and partial
unique indexes.
• Cut month-end close time 6x by batching reconciliation queries and adding covering indexes.
TinyKV
Tech: Go, Raft
• Implemented a replicated key-value store with Raft leader election, log compaction
and crash recovery.
Technical Skills
Languages Python, Go, SQL
Backend FastAPI, Flask, REST APIs
Cloud & DevOps AWS, Docker, CI/CD, Git
"""


def test_pdf_layout_with_wrapped_bullets_and_unlabelled_skill_groups():
    facts = extract_facts(ONE_COLUMN_PDF_TEXT)["facts"]

    def of(kind):
        return [f["value"] for f in facts if f["kind"] == kind]

    assert of("employer") == ["Apache Airflow"]
    assert of("project") == ["Ledgerly", "TinyKV"]
    assert set(of("skill")) == {"Python", "Go", "SQL", "FastAPI", "Flask", "REST APIs", "AWS", "Docker", "CI/CD",
                                "Git"}


def test_a_lone_skill_line_keeps_its_first_word():
    facts = extract_facts("Jane Doe\nSkills\nSystems Design, Distributed Systems, Kafka\n")["facts"]
    assert "Systems Design" in {f["value"] for f in facts if f["kind"] == "skill"}

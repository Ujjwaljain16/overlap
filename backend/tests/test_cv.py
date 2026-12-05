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

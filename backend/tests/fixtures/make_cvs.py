"""Synthetic CVs for tests. Every person here is invented; no real CV is used anywhere.

Run directly to write the PDFs somewhere you can open them:  python tests/fixtures/make_cvs.py <out_dir>
"""

from __future__ import annotations

import sys
from pathlib import Path

from fpdf import FPDF

SINGLE_COLUMN = [
    ("title", "Asha Verma"),
    ("line", "asha.verma@example.com | Bengaluru"),
    ("head", "Education"),
    ("line", "Indian Institute of Technology Delhi"),
    ("line", "B.Tech, Computer Science and Engineering, 2021 - 2025"),
    ("head", "Experience"),
    ("line", "Software Engineering Intern, Razorpay | May 2024 - Jul 2024"),
    ("line", "- Built an internal API for payout reconciliation in Go and PostgreSQL"),
    ("head", "Projects"),
    ("line", "DocChat - retrieval-augmented chatbot over PDFs"),
    ("line", "- LangChain, FAISS and an open LLM; answers cite the page they came from"),
    ("line", "Splitwise clone - React and FastAPI"),
    ("head", "Skills"),
    ("line", "Languages: Python, Go, TypeScript"),
    ("line", "Frameworks: FastAPI, React, Docker, PostgreSQL"),
    ("head", "Interests"),
    ("line", "Badminton, music, open source"),
]

TWO_COLUMN_LEFT = [
    ("title", "Rohan Iyer"),
    ("line", "rohan.iyer@example.com"),
    ("head", "Skills"),
    ("line", "Kubernetes, Prometheus, Grafana"),
    ("line", "Python, Rust, Terraform"),
    ("head", "Interests"),
    ("line", "Cycling, science fiction"),
    ("head", "Education"),
    ("line", "IIT Madras"),
    ("line", "B.Tech Electrical Engineering, 2020 - 2024"),
]
TWO_COLUMN_RIGHT = [
    ("head", "Work Experience"),
    ("line", "Backend Intern at Shadowfax (Jun 2023 - Aug 2023)"),
    ("line", "- Moved delivery events from cron jobs to a Kafka pipeline"),
    ("head", "Projects"),
    ("line", "kube-cost - per-namespace cost dashboard for Kubernetes"),
    ("line", "- OpenTelemetry metrics, Grafana panels, Helm chart"),
]

STUDENT_NO_WORK = [
    ("title", "Meera Nair"),
    ("line", "meera.nair@example.com | Kochi"),
    ("head", "Education"),
    ("line", "NIT Trichy - B.Tech Computer Science, 2023 - 2027"),
    ("head", "Projects"),
    ("line", "VoiceNotes - speech-to-text notes app using Whisper"),
    ("line", "- Built during a hackathon organised by a student club at Google Developer Groups"),
    ("line", "Hostel mess menu bot - Telegram bot in Python"),
    ("head", "Technical Skills"),
    ("line", "Python, JavaScript, React, SQL"),
    ("head", "Hobbies"),
    ("line", "Travel, chess"),
]

EXPERIENCED = [
    ("title", "Vikram Rao"),
    ("line", "vikram.rao@example.com | Hyderabad"),
    ("head", "Professional Experience"),
    ("line", "Atlassian | Senior Software Engineer | Jan 2022 - Present"),
    ("line", "- Led the migration of an internal billing service to event sourcing"),
    ("line", "Software Engineer"),
    ("line", "Microsoft, Hyderabad"),
    ("line", "Jul 2019 - Dec 2021"),
    ("line", "- Azure Monitor ingestion pipeline"),
    ("line", "SDE Intern at Flipkart (2018)"),
    ("head", "Education"),
    ("line", "BITS Pilani, B.E. Computer Science, 2015 - 2019"),
    ("head", "Skills"),
    ("line", "Java, Kotlin, Kafka, Kubernetes, AWS"),
]


def _write(pdf: FPDF, rows: list[tuple[str, str]], x: float, width: float) -> None:
    for style, text in rows:
        pdf.set_x(x)
        if style == "title":
            pdf.set_font("Helvetica", "B", 16)
        elif style == "head":
            pdf.ln(2)
            pdf.set_x(x)
            pdf.set_font("Helvetica", "B", 12)
        else:
            pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(width, 6, text, new_x="LMARGIN", new_y="NEXT")


def single(rows: list[tuple[str, str]], path: Path) -> Path:
    pdf = FPDF()
    pdf.add_page()
    _write(pdf, rows, 10, 190)
    pdf.output(str(path))
    return path


def two_column(path: Path) -> Path:
    pdf = FPDF()
    pdf.add_page()
    _write(pdf, TWO_COLUMN_LEFT, 10, 85)
    pdf.set_y(20)
    _write(pdf, TWO_COLUMN_RIGHT, 105, 95)
    pdf.output(str(path))
    return path


def scanned(path: Path) -> Path:
    """Only vector shapes, no text layer: what a scanned CV looks like to a text extractor."""
    pdf = FPDF()
    pdf.add_page()
    for i in range(12):
        pdf.rect(10, 15 + i * 12, 150 - i * 7, 4, style="F")
    pdf.output(str(path))
    return path


def build_all(out: Path) -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    malformed = out / "malformed.pdf"
    malformed.write_bytes(b"%PDF-1.4\n1 0 obj << /Type /Catalog >> broken stream without xref")
    return {
        "single_column": single(SINGLE_COLUMN, out / "single_column.pdf"),
        "two_column": two_column(out / "two_column.pdf"),
        "student_no_work": single(STUDENT_NO_WORK, out / "student_no_work.pdf"),
        "experienced": single(EXPERIENCED, out / "experienced.pdf"),
        "scanned": scanned(out / "scanned.pdf"),
        "malformed": malformed,
    }


if __name__ == "__main__":
    for name, p in build_all(Path(sys.argv[1] if len(sys.argv) > 1 else "cv_fixtures")).items():
        print(name, p)

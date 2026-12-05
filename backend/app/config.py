"""Settings from environment variables (see .env.example). No secrets live in code or the repo."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env reader so local setup needs no extra dependency. Real env vars win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    db_path: Path
    test_inbox: str
    mail_transport: str  # "capture" (default, no credentials) or "smtp"
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    smtp_from: str
    ollama_url: str
    ollama_model: str
    cors_origin: str


def load_settings() -> Settings:
    _load_dotenv(BACKEND_DIR.parent / ".env")
    transport = os.environ.get("MAIL_TRANSPORT", "capture").lower()
    if transport not in ("capture", "smtp"):
        raise ValueError("MAIL_TRANSPORT must be 'capture' or 'smtp'")
    return Settings(
        db_path=Path(os.environ.get("OVERLAP_DB", BACKEND_DIR / "data" / "overlap.db")),
        test_inbox=os.environ.get("TEST_INBOX", "you@example.com"),
        mail_transport=transport,
        smtp_host=os.environ.get("SMTP_HOST", "smtp.gmail.com"),
        smtp_port=int(os.environ.get("SMTP_PORT", "465")),
        smtp_user=os.environ.get("SMTP_USER", ""),
        smtp_password=os.environ.get("SMTP_PASSWORD", ""),
        smtp_from=os.environ.get("SMTP_FROM", os.environ.get("SMTP_USER", "")),
        ollama_url=os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434"),
        ollama_model=os.environ.get("OLLAMA_MODEL", "qwen2.5:3b"),
        cors_origin=os.environ.get("CORS_ORIGIN", "http://localhost:5173"),
    )

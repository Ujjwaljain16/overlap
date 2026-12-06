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


# Both speak the OpenAI-compatible chat API, so one client covers them.
LLM_DEFAULTS = {
    "groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-20b"),
    "ollama": ("http://127.0.0.1:11434/v1", "qwen2.5:3b"),
}


@dataclass(frozen=True)
class Settings:
    db_path: Path | str  # a SQLite file, or the Postgres URL when DB_BACKEND=postgres
    test_inbox: str
    mail_transport: str  # "capture" (default, no credentials), "smtp", or "brevo" (HTTPS; for hosts blocking SMTP)
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    smtp_from: str  # the From address for both smtp and brevo (MAIL_FROM, or SMTP_FROM)
    llm_provider: str  # "groq", "ollama" or "none" (template only)
    llm_base_url: str
    llm_model: str
    llm_api_key: str
    llm_timeout_s: float
    ai_daily_limit: int  # global ceiling on model calls per UTC day; over it, drafts fall back to the template
    cors_origins: tuple[str, ...]  # sites allowed to call the API from a browser (CORS_ORIGIN, comma separated)
    auth_mode: str = "none"  # "none" (one local user) or "supabase" (signed-in users; needs Postgres)
    supabase_url: str = ""
    brevo_api_key: str = ""
    # Per signed-in user per UTC day (hosted only; the local app has one user and only the global ceiling).
    ai_user_daily_limit: int = 30
    ai_demo_daily_limit: int = 10
    send_user_daily_limit: int = 10  # real test deliveries; over it, the email stays in the outbox
    supabase_anon_key: str = ""  # the project's public (publishable/anon) key, for the server-side user lookup


def load_settings() -> Settings:
    _load_dotenv(BACKEND_DIR.parent / ".env")
    transport = os.environ.get("MAIL_TRANSPORT", "capture").lower()
    if transport not in ("capture", "smtp", "brevo"):
        raise ValueError("MAIL_TRANSPORT must be 'capture', 'smtp' or 'brevo'")
    provider = os.environ.get("LLM_PROVIDER", "groq" if os.environ.get("GROQ_API_KEY") else "none").lower()
    if provider not in LLM_DEFAULTS and provider != "none":
        raise ValueError("LLM_PROVIDER must be 'groq', 'ollama' or 'none'")
    base_url, model = LLM_DEFAULTS.get(provider, ("", ""))
    backend = os.environ.get("DB_BACKEND", "sqlite").lower()
    if backend == "postgres":
        if not os.environ.get("DATABASE_URL"):
            raise ValueError("DB_BACKEND=postgres needs DATABASE_URL")
        db: Path | str = os.environ["DATABASE_URL"].strip()
    elif backend == "sqlite":
        db = Path(os.environ.get("OVERLAP_DB", BACKEND_DIR / "data" / "overlap.db"))
    else:
        raise ValueError("DB_BACKEND must be 'sqlite' or 'postgres'")
    auth_mode = os.environ.get("AUTH_MODE", "none").lower()
    if auth_mode not in ("none", "supabase"):
        raise ValueError("AUTH_MODE must be 'none' or 'supabase'")
    supabase_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    supabase_key = os.environ.get("SUPABASE_ANON_KEY", "").strip()
    if auth_mode == "supabase":
        if backend != "postgres":
            raise ValueError("AUTH_MODE=supabase needs DB_BACKEND=postgres (row-level security keeps users apart)")
        if not supabase_url.startswith("https://") or not supabase_key:
            raise ValueError("AUTH_MODE=supabase needs SUPABASE_URL and SUPABASE_ANON_KEY")
    return Settings(
        db_path=db,
        test_inbox=os.environ.get("TEST_INBOX", "you@example.com"),
        mail_transport=transport,
        smtp_host=os.environ.get("SMTP_HOST", "smtp.gmail.com"),
        smtp_port=int(os.environ.get("SMTP_PORT", "465")),
        smtp_user=os.environ.get("SMTP_USER", ""),
        smtp_password=os.environ.get("SMTP_PASSWORD", ""),
        smtp_from=os.environ.get("MAIL_FROM") or os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER", ""),
        brevo_api_key=os.environ.get("BREVO_API_KEY", ""),
        llm_provider=provider,
        llm_base_url=os.environ.get("LLM_BASE_URL", base_url),
        llm_model=os.environ.get("LLM_MODEL", model),
        llm_api_key=os.environ.get("GROQ_API_KEY", "") if provider == "groq" else "",
        llm_timeout_s=float(os.environ.get("LLM_TIMEOUT_S", "30")),
        ai_daily_limit=int(os.environ.get("AI_DAILY_LIMIT", "800")),
        ai_user_daily_limit=int(os.environ.get("AI_USER_DAILY_LIMIT", "30")),
        ai_demo_daily_limit=int(os.environ.get("AI_DEMO_DAILY_LIMIT", "10")),
        send_user_daily_limit=int(os.environ.get("SEND_USER_DAILY_LIMIT", "10")),
        cors_origins=tuple(o.strip().rstrip("/") for o in os.environ.get(
            "CORS_ORIGIN", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()),
        auth_mode=auth_mode,
        supabase_url=supabase_url,
        supabase_anon_key=supabase_key,
    )

"""One small client for OpenAI-compatible chat endpoints (Groq hosted, Ollama local).

Every call is recorded in `ai_calls` (no prompt or output text, only model, latency, tokens and outcome), which
feeds the daily ceiling and the evaluation numbers.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

from app.config import Settings
from app.db import now

MAX_RATE_WAIT_S = 20.0


def _retry_after(r: httpx.Response) -> float | None:
    try:
        return float(r.headers["retry-after"])
    except (KeyError, ValueError):
        return None


class LLMUnavailable(Exception):
    """No provider configured, quota reached, network/HTTP error or unparseable output."""


class LLMBadOutput(LLMUnavailable):
    """The provider answered, but the output wasn't valid against the schema: worth one more try."""


@dataclass
class ChatResult:
    data: dict
    model: str
    latency_ms: int
    tokens: int | None


class LLM:
    def __init__(self, settings: Settings, conn: sqlite3.Connection | None = None,
                 transport: httpx.BaseTransport | None = None, user_id: str | None = None,
                 user_limit: int | None = None):
        self.s = settings
        self.conn = conn
        self.transport = transport
        self.user_id = user_id
        self.user_limit = user_limit  # None: only the global ceiling applies

    @property
    def name(self) -> str:
        return f"{self.s.llm_provider}:{self.s.llm_model}"

    @property
    def enabled(self) -> bool:
        if self.s.llm_provider == "none":
            return False
        return self.s.llm_provider != "groq" or bool(self.s.llm_api_key)

    def calls_today(self) -> int:
        if self.conn is None:
            return 0
        day = datetime.now(UTC).date().isoformat()
        return self.conn.execute("SELECT COUNT(*) FROM ai_calls WHERE at >= ?", (day,)).fetchone()[0]

    def user_calls_today(self) -> int:
        if self.conn is None or self.user_id is None:
            return 0
        day = datetime.now(UTC).date().isoformat()
        return self.conn.execute("SELECT COUNT(*) FROM ai_calls WHERE at >= ? AND user_id = ?",
                                 (day, self.user_id)).fetchone()[0]

    def _record(self, purpose: str, outcome: str, latency_ms: int, tokens: int | None) -> None:
        if self.conn is None:
            return
        if self.user_id is None:
            self.conn.execute("INSERT INTO ai_calls(purpose, model, outcome, latency_ms, tokens, at) "
                              "VALUES (?, ?, ?, ?, ?, ?)", (purpose, self.name, outcome, latency_ms, tokens, now()))
        else:
            self.conn.execute("INSERT INTO ai_calls(user_id, purpose, model, outcome, latency_ms, tokens, at) "
                              "VALUES (?, ?, ?, ?, ?, ?, ?)",
                              (self.user_id, purpose, self.name, outcome, latency_ms, tokens, now()))

    def chat_json(self, purpose: str, messages: list[dict], schema: dict, temperature: float = 0.4) -> ChatResult:
        if not self.enabled:
            raise LLMUnavailable("no AI provider configured")
        if self.calls_today() >= self.s.ai_daily_limit:
            raise LLMUnavailable("daily AI limit reached")
        if self.user_limit is not None and self.user_calls_today() >= self.user_limit:
            raise LLMUnavailable("your daily AI allowance is used up; it resets at midnight UTC")
        body: dict = {
            "model": self.s.llm_model,
            "messages": messages,
            "temperature": temperature,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": purpose, "strict": True, "schema": schema}},
        }
        if self.s.llm_provider == "groq" and "gpt-oss" in self.s.llm_model:
            body["reasoning_effort"] = "low"  # short structured writing doesn't need long hidden reasoning
        headers = {"Authorization": f"Bearer {self.s.llm_api_key}"} if self.s.llm_api_key else {}
        start = time.perf_counter()
        latency = 0
        try:
            with httpx.Client(timeout=self.s.llm_timeout_s, transport=self.transport) as client:
                url = f"{self.s.llm_base_url.rstrip('/')}/chat/completions"
                r = client.post(url, json=body, headers=headers)
                wait = _retry_after(r)
                if r.status_code == 429 and wait is not None and wait <= MAX_RATE_WAIT_S:
                    # free tiers cap tokens per minute; a short wait is better than a template email
                    self._record(purpose, "http_429", int((time.perf_counter() - start) * 1000), None)
                    time.sleep(wait)
                    r = client.post(url, json=body, headers=headers)
            latency = int((time.perf_counter() - start) * 1000)
            if r.status_code != 200:
                self._record(purpose, f"http_{r.status_code}", latency, None)
                try:
                    err = r.json()["error"]
                    detail, code = str(err.get("message", ""))[:200], err.get("code")
                except (ValueError, KeyError, TypeError, AttributeError):
                    detail, code = "", None
                if code == "json_validate_failed":
                    # a sampling miss against the strict schema; another try usually succeeds
                    raise LLMBadOutput("the model's output didn't match the JSON schema")
                if r.status_code == 429:
                    raise LLMUnavailable("the AI provider's rate limit was reached")
                detail = re.sub(r"\borg_\w+", "[org]", detail)
                raise LLMUnavailable(f"provider returned HTTP {r.status_code}" + (f": {detail}" if detail else ""))
            payload = r.json()
            content = payload["choices"][0]["message"]["content"]
            data = json.loads(content)
        except httpx.HTTPError as exc:
            self._record(purpose, "network_error", int((time.perf_counter() - start) * 1000), None)
            raise LLMUnavailable(f"provider unreachable: {type(exc).__name__}") from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            self._record(purpose, "bad_output", latency, None)
            raise LLMBadOutput("provider returned output that isn't the expected JSON") from exc
        tokens = (payload.get("usage") or {}).get("total_tokens")
        self._record(purpose, "ok", latency, tokens)
        return ChatResult(data=data, model=payload.get("model", self.s.llm_model), latency_ms=latency, tokens=tokens)


def for_user(settings: Settings, conn: sqlite3.Connection, who) -> LLM:
    """The model client for a request, with that user's daily allowance (hosted only)."""
    if settings.auth_mode == "none":
        return LLM(settings, conn)
    limit = settings.ai_demo_daily_limit if who.anonymous else settings.ai_user_daily_limit
    return LLM(settings, conn, user_id=who.user_id, user_limit=limit)

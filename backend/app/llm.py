"""One small client for OpenAI-compatible chat endpoints (Groq hosted, Ollama local).

Every call is recorded in `ai_calls` (no prompt or output text, only model, latency, tokens and outcome), which
feeds the daily ceiling and the evaluation numbers.
"""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

from app.config import Settings
from app.db import now


class LLMUnavailable(Exception):
    """No provider configured, quota reached, network/HTTP error or unparseable output."""


@dataclass
class ChatResult:
    data: dict
    model: str
    latency_ms: int
    tokens: int | None


class LLM:
    def __init__(self, settings: Settings, conn: sqlite3.Connection | None = None,
                 transport: httpx.BaseTransport | None = None):
        self.s = settings
        self.conn = conn
        self.transport = transport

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

    def _record(self, purpose: str, outcome: str, latency_ms: int, tokens: int | None) -> None:
        if self.conn is not None:
            self.conn.execute("INSERT INTO ai_calls(purpose, model, outcome, latency_ms, tokens, at) "
                              "VALUES (?, ?, ?, ?, ?, ?)", (purpose, self.name, outcome, latency_ms, tokens, now()))

    def chat_json(self, purpose: str, messages: list[dict], schema: dict, temperature: float = 0.4) -> ChatResult:
        if not self.enabled:
            raise LLMUnavailable("no AI provider configured")
        if self.calls_today() >= self.s.ai_daily_limit:
            raise LLMUnavailable("daily AI limit reached")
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
                r = client.post(f"{self.s.llm_base_url.rstrip('/')}/chat/completions", json=body, headers=headers)
            latency = int((time.perf_counter() - start) * 1000)
            if r.status_code != 200:
                self._record(purpose, f"http_{r.status_code}", latency, None)
                raise LLMUnavailable(f"provider returned HTTP {r.status_code}")
            payload = r.json()
            content = payload["choices"][0]["message"]["content"]
            data = json.loads(content)
        except httpx.HTTPError as exc:
            self._record(purpose, "network_error", int((time.perf_counter() - start) * 1000), None)
            raise LLMUnavailable(f"provider unreachable: {type(exc).__name__}") from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            self._record(purpose, "bad_output", latency, None)
            raise LLMUnavailable("provider returned output that isn't the expected JSON") from exc
        tokens = (payload.get("usage") or {}).get("total_tokens")
        self._record(purpose, "ok", latency, tokens)
        return ChatResult(data=data, model=payload.get("model", self.s.llm_model), latency_ms=latency, tokens=tokens)

"""E7: AI-written emails on the real dataset for the three personas, measured.

Usage (from backend/):  python -m scripts.ai_eval [per_persona] [model]
Needs LLM_PROVIDER/GROQ_API_KEY in .env. Writes every email with its check results to
docs/experiments/ai_eval_<model>.md for a hand check, and prints the summary numbers.
The personas are invented and founder facts are public and sourced, so the output is safe to commit.
"""

from __future__ import annotations

import dataclasses
import json
import re
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

from app.compose import angles_for
from app.config import load_settings
from app.db import connect, init_db
from app.grounded import generate
from app.llm import LLM
from app.matching import User, load_founders, rank
from pipeline.build import DATA, seed
from tests.fixtures.personas import PERSONAS

OUT_DIR = Path(__file__).resolve().parents[2] / "docs" / "experiments"


def pct(values: list[int], q: float) -> int:
    return sorted(values)[min(len(values) - 1, int(q * len(values)))] if values else 0


def main(per_persona: int, model: str | None) -> None:
    settings = load_settings()
    if model:
        settings = dataclasses.replace(settings, llm_model=model)
    conn = connect(":memory:")
    init_db(conn)
    seed(conn, json.loads((DATA / "startups.json").read_text(encoding="utf-8"))["companies"])
    founders = load_founders(conn)
    llm = LLM(settings, conn)
    if not llm.enabled:
        sys.exit("No AI provider configured: set LLM_PROVIDER and GROQ_API_KEY in .env")

    rows, report = [], [f"# E7 run: {llm.name}", ""]
    for name, persona in PERSONAS.items():
        facts = [{**f, "id": i} for i, f in enumerate(persona["facts"], 1)]
        user = User(facts=facts, answers=persona["answers"])
        for r in rank(user, founders)[:per_persona]:
            founder = r["founder"]
            angle = angles_for(r, founder)[0]
            out = generate(llm, user, founder, angle, {"name": persona["name"]})
            if "rate limit" in (out["ai"]["fallback_reason"] or ""):
                time.sleep(60)  # the free tier's per-minute cap shouldn't count against the model's quality
                out = generate(llm, user, founder, angle, {"name": persona["name"]})
            rows.append({"persona": name, "founder": founder.name, **out})
            meta = out["ai"]
            report += [f"## {name} → {founder.name} ({founder.company['name']}) · angle: {angle['id']}",
                       f"generator **{out['generator']}** · attempts {meta['attempts']} · {meta['latency_ms']} ms · "
                       f"{meta['tokens']} tokens" + (f" · fallback: {meta['fallback_reason']}"
                                                     if meta["fallback_reason"] else ""), "",
                       f"**{out['subject']}**", "", out["body"], ""]
            for n, errs in enumerate(meta.get("errors_by_attempt", []), 1):
                if errs:
                    report += [f"Attempt {n} caught: " + "; ".join(errs), ""]
            print(f"{name:<11} {founder.name:<22} {out['generator']:<8} attempts {meta['attempts']} "
                  f"{meta['latency_ms']:>5} ms")

    ai = [r for r in rows if r["generator"] == "ai"]
    latencies = [r["ai"]["latency_ms"] for r in rows if r["ai"]["attempts"]]
    tokens = [r["ai"]["tokens"] for r in rows if r["ai"]["tokens"]]
    first_try = sum(1 for r in ai if r["ai"]["attempts"] == 1)
    def kind(error: str) -> str:
        return re.sub(r"'[^']*'", "…", re.sub(r"^sentence \d+ \((\w+)\): ", r"\1: ", error))

    kinds = Counter(kind(e) for r in rows for e in r["ai"]["errors"] if r["generator"] == "template")
    caught = Counter(kind(e) for r in rows for errs in r["ai"].get("errors_by_attempt", []) for e in errs)
    summary = [
        "## Summary", "",
        f"- Emails: {len(rows)}; written by AI: {len(ai)} ({100 * len(ai) // max(1, len(rows))}%), "
        f"passed on the first try: {first_try}, after one retry: {len(ai) - first_try}, "
        f"fell back to the template: {len(rows) - len(ai)}",
        f"- Latency per email (incl. retry): p50 {pct(latencies, 0.5)} ms, p95 {pct(latencies, 0.95)} ms",
        f"- Tokens per email: mean {statistics.mean(tokens):.0f}" if tokens else "- Tokens: not reported",
        f"- Words per AI email: mean {statistics.mean(len(r['body'].split()) for r in ai):.0f}" if ai else "",
        "- Check failures behind fallbacks: " + (", ".join(f"{k} × {v}" for k, v in kinds.most_common())
                                                  or "none"),
        "- Everything the checker caught, all attempts: " + (", ".join(f"{k} × {v}" for k, v in caught.most_common())
                                                             or "none"),
        "- Hand check for unsupported claims: _to do (read every email above)_", "",
    ]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"ai_eval_{re.sub(r'[^a-z0-9]+', '-', settings.llm_model.lower())}.md"
    path.write_text("\n".join(report[:2] + summary + report[2:]) + "\n", encoding="utf-8")
    print("\n".join(summary))
    print(f"Written: {path}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 10, sys.argv[2] if len(sys.argv) > 2 else None)

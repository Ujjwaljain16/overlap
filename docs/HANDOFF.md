# Handoff: read this first when resuming on any machine

This repo is built incrementally and pushed after every step. If you are a person or an AI agent picking this up:

1. Read `docs/PLAN_V3.md` first: the production plan (hosted, multi-user, Supabase). It overrides `docs/PLAN.md`
   on deployment, auth, data layer and sending. `docs/PLAN.md` §19–20 still hold for everything else.
2. Read `docs/EXPERIMENTS.md`: what was measured and decided about data sources (E1–E6).
3. Continue from the first unchecked item under **Status**. After each meaningful step: run the tests, update
   this file, commit (small commits, explicit file staging, **no AI attribution / Co-Authored-By lines**), push.

Deadline: **Mon 7 Dec 2026, 6 PM IST** (internal target 4 PM). Mapped study: `docs/MAPPED_NOTES.md`.

## Setup on a fresh machine
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements-dev.txt     # macOS/Linux: .venv/bin/pip
cd ..\frontend
npm install
```
Python 3.11, Node 22. Raw third-party datasets are **not** in git. Re-download them into `backend/data/raw/`:
```bash
mkdir -p backend/data/raw && cd backend/data/raw
curl -sSfLo startups_india.json https://raw.githubusercontent.com/yigitmeteozcan/startups/main/data/by-country/india.json
curl -sSfLo yc_companies_hf.csv https://huggingface.co/datasets/datahiveai/ycombinator-companies/resolve/main/yc-companies.csv
curl -sSfLo arthaive_funding.ts https://raw.githubusercontent.com/kunthive-Labs/Arthaive/main/data/funding-data.ts
curl -sSfLo awesome_india.md https://raw.githubusercontent.com/rshetye/AwesomeIndiaStartups/main/README.md
cd ../../.. && python -I docs/experiments/measure_datasets.py
```

## Status
- [x] Brief analysed, Mapped studied, plan v2 frozen (`docs/PLAN.md`)
- [x] Repo scaffold: backend venv + pinned deps, Vite React-TS template in `frontend/` (untouched)
- [x] `backend/app/net.py`: SSRF-safe, robots-respecting, cached fetcher (+ `get_api` for allowlisted APIs)
- [x] `backend/pipeline/fetch.py`: official-page fetch for curation (ran on 10 seeds, see E2)
- [x] Dataset investigation with measured coverage (E4) → discovery = Arthaive (2024+) ∪ accelerator India set
- [x] `backend/app/schema.sql` drafted (facts + fact_sources, email evidence dimensions, drafts.edited, deliveries
      idempotency, outreach, events)
- [x] `backend/pipeline/shortlist.py` -> `backend/data/shortlist.csv` (791 candidates, scored; see E4)
- [x] First 10 curated in `backend/data/curated/<slug>.json` (`pipeline/dossier.py` helps gather facts per slug)
- [x] `backend/pipeline/build.py` validates -> `backend/data/startups.json` -> `--seed` loads SQLite (E5)
- [x] `backend/tests/test_pipeline.py` (11 tests). Run from `backend/`: `.venv/Scripts/python -m pytest`,
      `.venv/Scripts/python -m ruff check app pipeline tests`
- [x] Backend API (`backend/app/`): `cv.py` (extraction + excerpts), `matching.py` (two scores, unknowns, floor),
      `compose.py` (angles + deterministic composer + facts used), `mailer.py` (capture/smtp, test inbox only),
      routers `profile_api`, `people_api`, `outreach_api`, `data_api`; `main.py` seeds from `startups.json` on
      first start. 44 tests. Persona evaluation: `python -m scripts.persona_eval` (E6)
- [x] Frontend (`frontend/src`): `api.ts` client, `ui.tsx` shared pieces, `pages/` Background, Discover (table +
      dossier), Messages (editor, facts used, test send, outbox), Outreach (funnel, status, timeline), Data.
      Plain CSS, hash routes, no extra deps. `npm run build` + `npm run lint` clean (lint: 6 style warnings).
      Clicked through all 5 screens in a real browser on 5 Dec (paste CV -> save -> rank -> dossier -> draft ->
      edit -> test send captured to test inbox only -> status drafted/sent/replied -> timeline).
- [x] Working single-user app tagged `v2-local` (keep it runnable until the hosted version passes E2E)
- [x] AI emails (`app/llm.py`, `app/grounded.py`): Groq GPT-OSS 20B by default when `GROQ_API_KEY` is set,
      Ollama optional, template fallback. Fact-cited JSON output, claim checker, one retry. `ai_calls` logs model,
      latency and tokens only. Drafts are labelled AI / template / edited. Tests: `tests/test_grounded.py`
- [x] Founder email discovery (`python -m pipeline.emails [--cold]`): official pages + naming conventions + MX,
      no SMTP probing, nothing sent. Writes `docs/EMAIL_REPORT.md` (aggregates, redacted). Tests: `tests/test_emails.py`
- [ ] **NEXT:** real Groq run once the key is in `.env` → E7 in EXPERIMENTS (pass rate, fallbacks, latency, tokens,
      hand check of 30 emails, 20B vs 120B)
- [ ] Embeddings (Workers AI bge-small) + semantic-fit signal (E8); LLM CV extraction (E9)
- [ ] Postgres + RLS, auth, deploy (PLAN_V3 §9 steps 4–6)
- [ ] Dataset 10 -> 25, then README, METHODOLOGY.md, WALKTHROUGH.md, screenshots, demo video (user)

## Running the app (two terminals)
```powershell
cd frontend; npm run dev        # http://127.0.0.1:5173, proxies /api to :8000
```

## Running the backend
```powershell
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
The first start creates `backend/data/overlap.db` from `data/startups.json`. Main endpoints (all under `/api`):
`POST profile/cv` (multipart `file`), `POST profile/text`, `GET|PUT|DELETE profile`, `GET people?alpha=&sector=&stage=&q=`,
`GET people/{id}` (dossier + angles), `POST drafts {person_id, angle_id?, replace?, confirm_overwrite_edits?}`,
`POST drafts/bulk`, `PATCH drafts/{id}`, `POST drafts/{id}/regenerate`, `POST drafts/{id}/test-send {idempotency_key}`,
`GET drafts/{id}/eml`, `GET outbox`, `GET outreach`, `POST outreach/{pid}/status {to}`, `PATCH outreach/{pid}`,
`GET events?person_id=`, `GET transitions`, `GET data/coverage`, `GET companies`, `GET|PUT settings`, `GET health`.

## Email discovery rules
- Individual addresses stay in the local DB (gitignored). The repo only gets aggregates and redacted examples.
- No SMTP probing of real mailboxes and nothing is ever sent to a founder.

## Notes for whoever continues
- Every fact needs a source URL + retrieved date. Unknown stays absent. Never invent founder facts. Store derived
  facts (e.g. "IIT Bombay", "ex-Google"), not copied bio prose.
- Seed companies already fetched for E2 (`backend/data/seed.csv`): SigNoz, Appsmith, Sarvam AI, TrueFoundry and
  Cashfree name founders on their own sites. Zluri was acquired (exclude). Hasura, Juspay, Atlan and Portkey need
  another founder source.
- Never send email to a real founder. Delivery goes only to `TEST_INBOX` (capture transport by default).
- Wikipedia API returns 403 without contact info in the User-Agent. Don't add personal info; Wikipedia isn't needed.

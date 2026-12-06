# Overlap

*Find the right founders. Start conversations worth having.*

Overlap helps a student or early-career engineer reach founders of Indian startups (AI, developer tools, B2B
SaaS, fintech). You add your CV; Overlap ranks 204 founders across 90 startups by **career fit** and **shared
background**, shows a sourced dossier for each, drafts a short email built only from checked facts, lets you
edit it and send a **test to your own inbox**, and tracks the conversation.

It never emails a founder. The server fixes the recipient of every send to your own test inbox.

- **Methodology** (approach, data, email finding, matching, costs, limits): [docs/METHODOLOGY.md](docs/METHODOLOGY.md)
- **Experiments** behind each decision: [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md)
- **Founder-email report** on the real sample: [docs/EMAIL_REPORT.md](docs/EMAIL_REPORT.md)

## The flow

1. **Get started** (`#start`). Drop a CV (PDF, Word or text), paste it, or fill it in by hand. Say what you want
   (sectors, stage, roles) and a little about yourself. Check the facts Overlap read; nothing is used until you
   confirm it.
2. **Discover** (`#discover`). Founders ranked for you, with chips showing what connects you ("IIT Madras",
   "Ex-Microsoft", "FastAPI · observability"). "Your next 10" drafts the top ten in one click. A slider sets how
   much career fit counts against shared background. Click a founder for the dossier: angles for the email,
   sourced background, company facts, email evidence, and "Why this rank?".
3. **Messages** (`#messages`). Review drafts one by one ("Draft 3 of 10"). Every sentence lists the facts behind
   it. Switch angle, regenerate the wording, edit, export `.eml`, or send a test to yourself. "I sent it" marks
   a founder as contacted once you've sent it from your own mail.
4. **Outreach** (`#outreach`). Funnel (drafted → sent → replied → call booked), statuses, follow-up dates and a
   timeline per founder.
5. **Data** (`#data`). Coverage of the database: companies, founders, facts, sources, and email evidence.

## Run it locally

Needs **Python 3.11+** and **Node 22+**. No API key or account is needed: without a key the email writer uses
the deterministic template, and test emails are kept in the app's own test outbox.

```bash
git clone https://github.com/Ujjwaljain16/overlap.git
cd overlap

# backend
cd backend
python -m venv .venv
# Windows: .venv\Scripts\pip ...   macOS/Linux: .venv/bin/pip ...
.venv/Scripts/pip install -r requirements-dev.txt
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# frontend (second terminal)
cd frontend
npm install
npm run dev            # http://127.0.0.1:5173  (proxies /api to :8000)
```

The first start creates `backend/data/overlap.db` from the committed snapshot `backend/data/startups.json`
(90 companies, 204 founders, every fact with its source) and the redacted email-evidence summaries in
`backend/data/email_summaries.json`.

### Optional settings

Copy `.env.example` to `.env` at the repo root. Everything has a working default.

| Setting | What it does |
|---|---|
| `TEST_INBOX` | Where test emails go. Sends never reach founders. |
| `MAIL_TRANSPORT=smtp` + `SMTP_*` | Deliver tests to `TEST_INBOX` through your own mailbox (e.g. a Gmail app password). Default `capture` keeps them in the app's test outbox. |
| `MAIL_TRANSPORT=brevo` + `BREVO_API_KEY` | Deliver tests over Brevo's HTTPS API, for hosts that block SMTP ports (e.g. Render's free tier). |
| `LLM_PROVIDER=groq` + `GROQ_API_KEY` | AI-written emails with open-weight GPT-OSS 20B on Groq's free tier, checked against the facts. `ollama` runs a local model instead. |
| `DB_BACKEND=postgres`, `AUTH_MODE=supabase` | Hosted multi-user mode (Supabase Postgres with row-level security, Google sign-in). See [docs/HANDOFF.md](docs/HANDOFF.md). |

Never put keys in the repo; `.env` is gitignored.

## Rebuild the data (optional)

```bash
cd backend
.venv/Scripts/python -m pipeline.build --seed      # rebuild the snapshot from curated + imported data and upsert it
.venv/Scripts/python -m pipeline.emails --cold     # founder email discovery on official pages; writes docs/EMAIL_REPORT.md
```

Email discovery reads only each company's own pages, honours robots.txt, waits a second between requests to a
host, does one MX lookup per domain, and never probes mailboxes or sends anything. Full addresses stay in the
local, gitignored database; the repo has redacted forms only (`p•••@signoz.io`).

## Checks

```bash
cd backend
.venv/Scripts/python -m pytest -q          # 144 tests (1 Postgres test skipped without TEST_DATABASE_URL)
.venv/Scripts/ruff check .
.venv/Scripts/python -m scripts.persona_eval   # ranking quality on three personas

cd ../frontend
npx tsc -b && npx oxlint src && npm run build
```

## Stack

React 19 + TypeScript (Vite) · FastAPI (Python) · SQLite locally, Postgres (Supabase) hosted · pypdf, dnspython ·
GPT-OSS 20B via Groq's free tier (optional) · no paid services. Running cost today: ₹0.

## Layout

```
backend/
  app/        API: profile (CV → facts), people (ranking, dossier), drafts (AI + checker, template), outreach
  pipeline/   offline: import datasets, curate, validate, build snapshot, email discovery
  data/       curated/*.json (hand-researched), startups.json (snapshot), email_summaries.json (redacted)
  tests/      pytest suite incl. awkward-CV fixtures and adversarial email-checker cases
  scripts/    persona_eval (ranking), ai_eval (AI email quality)
frontend/src/ pages: Landing, Start (onboarding), Discover, Messages, Outreach, Data
docs/         METHODOLOGY, EXPERIMENTS, EMAIL_REPORT, HANDOFF, plans
```

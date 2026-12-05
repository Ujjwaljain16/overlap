# Handoff: read this first when resuming on any machine

Overlap is the Proofr take-home: an AI cold-outreach tool for Indian startups (reference: mpped.com). A user adds
their CV, gets founders ranked with reasons, opens a sourced dossier, gets a personalised email that is checked
against facts, edits it, sends a **test** to their own inbox only, and tracks outreach.

Deadline: **Mon 7 Dec 2026, 6 PM IST** (internal target 4 PM). Remote: `github.com/Ujjwaljain16/overlap`
(private), branch `main`. The single-user local app as it was before the v3 work is tagged **`v2-local`**.

## How to work on this repo
1. Read `docs/PLAN_V3.md` (production plan; §9 order of work, §10 accounts, §12 AI layer). `docs/PLAN.md` is the
   frozen v2 plan; its §4 (email evidence) and §19–20 still hold where v3 doesn't override them.
2. Read `docs/EXPERIMENTS.md` (E1–E6, measured decisions) and `docs/EMAIL_REPORT.md`.
3. Continue from **What's left** below. After each step: tests + lint, update this file, small commits with
   explicit file staging, **no AI attribution / Co-Authored-By lines**, push.
4. Hard rules: never email a real founder (the server fixes the recipient); never probe real mailboxes over
   SMTP; never commit secrets (`.env` is gitignored; hosts get env vars); honour robots.txt when fetching;
   never fabricate a metric. The user has said third-party dataset licences are not a concern for this
   assignment, so derived data from the downloaded datasets is committed.

## Setup on a fresh machine
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements-dev.txt
cd ..\frontend
npm install
copy ..\.env.example ..\.env      # then fill in what you have; everything works with the defaults
```
Python 3.11, Node 22. Raw datasets are gitignored; re-download into `backend/data/raw/` only if you want to
re-run the importer or the dataset measurements:
```bash
mkdir -p backend/data/raw/contacts && cd backend/data/raw
curl -sSfLo startups_india.json https://raw.githubusercontent.com/yigitmeteozcan/startups/main/data/by-country/india.json
curl -sSfLo yc_companies_hf.csv https://huggingface.co/datasets/datahiveai/ycombinator-companies/resolve/main/yc-companies.csv
curl -sSfLo arthaive_funding.ts https://raw.githubusercontent.com/kunthive-Labs/Arthaive/main/data/funding-data.ts
curl -sSfLo awesome_india.md https://raw.githubusercontent.com/rshetye/AwesomeIndiaStartups/main/README.md
curl -sSfLo contacts/koushith_yc_all.csv https://raw.githubusercontent.com/Koushith/YC-startups/main/yc_funded_startups_all.csv
curl -sSfLo contacts/rummage_yc_s2024.csv https://huggingface.co/datasets/RummageLabs/ycombinator_s2024/resolve/main/yc_s2024.csv
```

## Running it
```powershell
cd backend; .\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
cd frontend; npm run dev          # http://127.0.0.1:5173, proxies /api to :8000
```
The first start creates `backend/data/overlap.db` (gitignored) from `backend/data/startups.json`. After changing
curated/imported data: `python -m pipeline.build --seed` (upserts companies, people and facts; leaves the user's
profile, drafts and outreach alone).

Checks (from `backend/`): `.venv\Scripts\python -m pytest -q` (109 tests on SQLite), `.venv\Scripts\ruff check .`.
From `frontend/`: `npx tsc -b`, `npx oxlint src`, `npm run build`.

The API tests can also run against Postgres: set `TEST_DATABASE_URL` (same form as `DATABASE_URL`) and run
`pytest tests/test_api.py`. They use a separate `overlap_test` schema, seeded on first use, with the user's tables
emptied before each test, so they never touch the real `public` tables.

### Environment variables (`.env` at the repo root; see `.env.example`)
| Variable | Default | Purpose |
|---|---|---|
| `TEST_INBOX` | you@example.com | The only address the app ever sends to |
| `MAIL_TRANSPORT` | capture | `capture` (stored in the app's outbox) or `smtp` |
| `SMTP_HOST/PORT/USER/PASSWORD/FROM` | gmail, 465 | Real test sends in local runs |
| `LLM_PROVIDER` | `groq` if `GROQ_API_KEY` is set, else `none` | `groq`, `ollama` or `none` (template only) |
| `GROQ_API_KEY` | — | Groq key (free tier). Only in `.env` / host env |
| `LLM_MODEL`, `LLM_BASE_URL`, `LLM_TIMEOUT_S` | `openai/gpt-oss-20b`, Groq URL, 30 | Overrides |
| `AI_DAILY_LIMIT` | 800 | Global model calls per UTC day; past it, the template is used and says so |
| `DB_BACKEND` | sqlite | `sqlite` (local file) or `postgres` (uses `DATABASE_URL`) |
| `DATABASE_URL` | — | Supabase **session pooler** URL (IPv4, port 5432). The direct `db.<ref>.supabase.co` host is IPv6-only and unreachable from this laptop and from Render |
| `TEST_DATABASE_URL` | — | Runs `tests/test_api.py` against Postgres in schema `overlap_test` |
| `HUNTER_API_KEY` | — | Hunter free tier, for the E10 benchmark only |
| `OVERLAP_DB`, `CORS_ORIGIN` | data/overlap.db, localhost:5173 | |

## What exists (state at the last commit)

### Data (90 companies, 204 founders, 847 facts)
- `backend/data/curated/*.json`: 10 hand-curated companies (official pages, careers, eng blogs, press), every fact
  with a source URL and retrieval date.
- `backend/data/imported/*.json`: 80 companies built by `python -m pipeline.import_datasets [limit]` from the
  accelerator dataset (Startup Portfolios API), the YC companies dataset (founder titles and bios), Arthaive
  (funding round, stage, article URL) and Koushith/YC-startups (drops acquired or inactive companies). Founder
  facts are derived values (institution, past employer) pulled from bios with conservative rules, checked by
  hand for junk. Hand-curated companies win on name clashes. Coverage: stage 85/90, hiring signal 30/90,
  founders with education 66/204, with a past employer 38/204, minimum useful profile 91/204.
- `python -m pipeline.build [--seed]` validates both folders, writes `data/startups.json`, optionally seeds.
- Other pipeline pieces: `pipeline/fetch.py` (official pages), `pipeline/shortlist.py` (E4 candidate list),
  `pipeline/dossier.py` (curation helper). `app/net.py` is the SSRF-safe, robots-respecting, cached fetcher.

### CV understanding (`app/cv.py`, `app/cv_ai.py`)
- Uploads: PDF, Word `.docx` (read without extra dependencies, zip-bomb guarded) and `.txt`; old `.doc` gets a
  clear message. Pasting text works too. Limits: 5 MB, 6 pages, 60k chars; scanned PDFs are flagged.
- Rules first: recognises decorated, numbered, letter-spaced (`E D U C A T I O N`), inline (`Skills: …`) and
  compound (`Education & Certifications`) headings; ignored sections (certifications, achievements,
  publications, summary, …) no longer leak into skills; role/company pairs in any order, LinkedIn
  role/company/dates/location blocks, `07/2023` and `Summer 2022` dates, `· 3 yrs` durations; description lines
  don't become projects; NIT/IIIT/IIM with any city. Tests: `tests/test_cv.py` with six layout fixtures in
  `tests/fixtures/cv_texts.py` plus the PDF fixtures.
- Model second pass (when a provider is configured): it proposes facts with a verbatim excerpt; a fact is kept
  only if the excerpt is in the CV and contains the value (alias-aware for colleges and employers). Merged
  after the rule facts, never replacing them. The user confirms everything. Tests: `tests/test_cv_ai.py`.

### Matching and ranking (`app/matching.py`)
Two separate scores: career fit (stack 30, domain 20, sector 25, hiring 15, stage 10) and shared background
(institution 50, employer 40, interest 20, city 10, capped 100); each signal is match / no_match / unknown;
rank = α·career + (1−α)·shared, α = 0.6, career floor 20. Persona eval: `python -m scripts.persona_eval`.
**Note:** the persona relevance labels only cover the original 10 companies, so P@k on the 90-company set is
understated until the labels are extended (label first, then look at the rankings).

### AI emails (`app/llm.py`, `app/grounded.py`)
- One OpenAI-compatible client for Groq (GPT-OSS 20B default, strict JSON schema, low reasoning effort) and
  Ollama. Every call is logged in `ai_calls` (model, outcome, latency, tokens; never text). Daily ceiling.
- The model writes sentences that cite fact ids from a packet (sender facts U*, founder F*, company C*).
  The checker rejects: unknown ids, uncited content, names/numbers not in the cited facts, borrowed experience
  ("I've built enterprise knowledge assistants" when the sender built a RAG chatbot), product-use and
  "following you" claims, durations, superlatives, links, a misleading subject, > 120 words. Facts that look
  like prompt injection never reach the model. One retry with the errors, then the template.
- Drafts are labelled AI / template (with the reason) / edited by you; the sidebar shows the active model.
- `python -m scripts.ai_eval [n] [model]` (E7) writes every email with each attempt's check errors to
  `docs/experiments/ai_eval_<model>.md` for a hand review. Run 1 (20B, before the fixes below) is kept as
  `docs/experiments/e7_run1_gpt-oss-20b.md`; see EXPERIMENTS.md E7.
- What the first real Groq runs taught us (all fixed, with regression tests):
  - the model writes fact ids inline, "(U1, F2)": stripped before checking (`strip_citations`);
  - it dropped `fact_ids` on the ask, and Groq's strict schema rejected the whole reply with HTTP 400
    `json_validate_failed`: the prompt now says the ask's list is empty, and a schema miss gets another attempt;
  - the free tier allows 8,000 tokens a minute (about 3 emails at ~1,800 tokens each): a 429 with
    `retry-after` ≤ 20 s waits once and retries; otherwise the template is used and says "rate limit";
    provider error text is shown without the Groq org id;
  - reading all 24 passed emails found ~10 with claims the checker missed. New rules: a project tied to an
    employer the sender's facts don't link ("At Microsoft I built kube-cost"), self-praise ("specialize",
    "extensively", "expertise"), empty praise ("reshaping", "shaping the future"), "graduate"/"alum" for a
    student, interests borrowed from company facts ("my passion for generative video"), and a founder's year
    stated of both people ("we both … 2022").

### Founder email discovery (`pipeline/emails.py`, `pipeline/email_report.py`)
- Official pages only (home, about, team, contact, careers, privacy policy, security.txt + matching links),
  addresses from text, `mailto:`, Cloudflare-obfuscated and `name [at] domain` forms, kept only on the company
  domain; founder match by naming convention; a published founder address reveals the convention for
  co-founders; MX lookup. Levels: published › pattern supported › domain OK (mailbox unknown) › no mail routing
  › unknown. No SMTP probing, nothing sent. Addresses stay in the local DB; the dossier shows a redacted address
  and what the level does and doesn't prove.
- Last cold run (`--cold`, before the dataset grew to 90): 10 companies / 23 founders, 186 requests, 200 s;
  2 published (both SigNoz founders, checked by hand), 21 domain-OK; all 10 domains on Google Workspace.
  `docs/EMAIL_REPORT.md` has the numbers and cost per 1,000 with three denominators.
- Contact datasets measured (E11 numbers, not yet written into EXPERIMENTS.md): Koushith/YC-startups lists an
  email for 28/208 Indian companies, mostly role inboxes, none matching our founder-level findings on the 4
  overlapping companies; RummageLabs S2024 has 0 Indian companies.
- Pricing checked on the official pages on 5 Dec 2026: Hunter free 50 credits/month, Starter $34/mo billed
  yearly ($408/yr, 24,000 credits) or $49 monthly; 1 credit per email found (failed searches free), 0.5 per
  verification. Snov.io trial 50 credits, Starter $39 for 1,000 (annual shows $29.25/mo). ZeroBounce 100 free
  validations/month with a business-domain signup; pay-as-you-go minimum $39 for 2,000.

### Database (`app/db.py`, `app/schema.sql`, `app/schema_pg.sql`)
- SQLite by default; `DB_BACKEND=postgres` uses `DATABASE_URL`. App SQL is written once in SQLite's dialect;
  `PgConnection` translates `?` placeholders, literal `%`, `INSERT OR IGNORE`, `lastrowid` (adds
  `RETURNING id` on tables with an id) and `BEGIN IMMEDIATE`, and returns rows readable by index or name.
- Requests borrow from a psycopg pool (`open_db`): a new TLS connection to the hosted database takes ~1 s.
- `schema_pg.sql` mirrors `schema.sql` (keep them in step) and turns on row-level security for every table
  with no policies, so Supabase's public REST API (anon/authenticated roles) can read nothing; only the backend
  role (table owner) reads and writes.
- Supabase project: ref `npkefttksrcxznzwtvrj`, region **ap-northeast-1 (Tokyo)**, Postgres 17.12, reached via
  the session pooler. Tokyo adds ~100 ms+ per round trip from India; host the API in Render's Singapore region.
- Still single-user: `user_id` columns, per-user RLS policies and the auth layer come next (step 6–7 below).

### Sending and outreach
Recipient fixed server-side to `TEST_INBOX`; `[TEST]` subject, intended-recipient header and note; transports
capture/smtp; idempotency key reserved before sending; ambiguous SMTP failures recorded as `unknown`, never
retried. Outreach states drafted → sent → replied / no_reply → call_booked → closed, labelled simulated, with
notes, follow-up dates and a timeline. Test delivery never changes outreach status.

### Frontend (`frontend/src`)
React 19 + Vite + TS, plain CSS, hash routes: landing (`#`), get-started (`#start`), Background, Discover
(table + dossier with signals, sources, email evidence), Messages (editor, facts used, origin label, test
send, outbox), Outreach (funnel, statuses, timeline), Data (coverage). Uploads accept PDF/DOCX/TXT.

### API (all under `/api`)
`GET|PUT|DELETE profile`, `POST profile/cv` (multipart `file`), `POST profile/text`,
`GET people?alpha=&sector=&stage=&q=&contacted=`, `GET people/{id}`, `POST drafts`, `POST drafts/bulk`,
`GET drafts`, `GET|PATCH drafts/{id}`, `POST drafts/{id}/regenerate`, `POST drafts/{id}/test-send`,
`GET drafts/{id}/eml`, `GET outbox`, `GET outreach`, `POST outreach/{pid}/status`, `PATCH outreach/{pid}`,
`GET events?person_id=`, `GET transitions`, `GET data/coverage`, `GET companies`, `GET|PUT settings`,
`GET health` (includes the active AI model).

## What's left to be production-ready end to end

### Needs you (accounts and keys; nothing goes in chat or git)
1. ~~Groq API key~~ done (in `.env`). ~~Hunter key~~ done (in `.env`).
2. ~~Supabase project~~ created (Tokyo; session pooler URL in `.env`). **Reset the database password**: the
   first one was pasted into a chat. Still to switch on: anonymous sign-ins and manual identity linking.
   The project's MCP server is configured in `.mcp.json` but needs `/mcp` → Authenticate in a terminal.
3. **Google OAuth client** (web, scopes `openid email profile`) added to Supabase Auth (PLAN_V3 §10).
4. **Hosting:** static host (Vercel or Cloudflare Pages) and API host (Render or Koyeb).
5. **Brevo** (or Resend) account with a verified sender: Render's free tier blocks outbound SMTP.
6. **Cloudflare account** for Workers AI embeddings (bge-small).
7. Demo video, the Methodology Google Doc (9 headings), the Tally submission, repo visibility / reviewer access.

### Engineering, in order (PLAN_V3 §9)
1. **E7:** run 1 on 20B done and hand-checked; checker extended. Next: rerun 20B with the new checker, run
   120B, hand-check both, record the comparison in EXPERIMENTS.md and pick the default model. Also E9: CV
   extraction precision/recall, rules vs rules+AI, on the fixtures.
2. **Email discovery v2 + E10:** `email-validator` for syntax; full DNS outcomes (MX, null MX, implicit A/AAAA
   routing, NXDOMAIN, timeout); check that the founder's name appears next to the address on the page (the
   SigNoz href/display mismatch from E2); use the company's published role inbox as a labelled fallback; dataset
   contacts as a separate evidence source; optional model extraction with verbatim checks; mailbox
   verification only against a local `aiosmtpd` test server (valid / invalid / catch-all); Hunter benchmark
   script; a seeded, stage-stratified sample of 30 founders from the 90 companies; write E10/E11 into
   EXPERIMENTS.md, refresh EMAIL_REPORT.md, add EMAIL_DISCOVERY.md; dossier evidence panel (source, identity,
   syntax, domain, mailbox, delivery as separate rows) and discovery stats on the Data page.
3. **Ranking quality on 90 companies:** extend persona relevance labels before looking, rerun E6.
4. **Semantic matching (E8):** Workers AI bge-small for corpus and user text, vectors stored with model id;
   a semantic-fit signal replacing the keyword domain signal (keyword taxonomy as fallback); ablation.
5. **AI founder enrichment:** run the model over imported founders' bios (only 74/181 have a background fact)
   with the same verbatim-excerpt rule; reviewed before committing.
6. **Postgres + multi-user:** done: adapter, pool, `schema_pg.sql` with RLS on, API tests runnable against
   Postgres. Left: confirm `tests/test_api.py` passes on Supabase, seed the real `public` schema
   (`DB_BACKEND=postgres python -m pipeline.build --seed`), `user_id` on
   profile/facts/drafts/deliveries/outreach/events/ai_calls (profile is a single row today), a non-owner app
   role with per-user policies (`user_id = current_setting('app.user_id')`, set per transaction) so RLS is
   tested under the deployed role, migrations, two-account isolation tests.
7. **Auth:** Supabase JWT verification (JWKS), Google + isolated anonymous demo sessions + linking; the send
   recipient comes from the server-side `/auth/v1/user` lookup with a confirmed email, else capture only.
8. **Sending + quotas:** Brevo HTTPS transport behind `deliver()`, per-user and global daily caps, per-user AI
   quotas (lower for anonymous), per-user AI caches keyed by model/prompt/schema versions, delete-account
   clears everything.
9. **Deploy:** backend Dockerfile, frontend build with the API base URL, CORS, GitHub Actions (ruff, pytest,
   tsc, oxlint, build), keep-alive ping, smoke script against the public URL.
10. **Copy that becomes untrue when hosted:** the landing page says "Runs on your laptop. No accounts, no API
    keys" and the FAQ says the CV "stays on your machine"; the get-started page says "Everything stays on this
    computer". Update these, add a privacy page (which AI provider sees CV text), sign-in UI and a demo banner.
11. **Hardening + E2E:** rate limits, logs without CV/email text, error states, full click-through on the
    hosted URL with two accounts, a fresh-clone `docker compose up` test (the local fallback submission).
12. **Docs:** README, DEPLOY, METHODOLOGY (Approach, Data sourcing, Email-finding method, Matching and
    personalisation, Tools and AI used, Tech stack and architecture, Costs, Limitations and trade-offs, Beyond
    the product), WALKTHROUGH, screenshots.

Cut order if time runs short: Turnstile → LLM angle ranking → anonymous-to-Google linking → hosted deploy
(submit local) → dataset growth. Never cut: email discovery report, grounded AI emails with checker and
fallback, test-only sending, the ranked list, the docs.

## Notes for whoever continues
- Every fact needs a source URL + retrieved date. Unknown stays absent. Store derived facts, not bio prose.
- SigNoz publishes founder emails, and one mailto's display text and href disagree: always check identity.
- Zluri was acquired (excluded). Hasura, Juspay, Atlan and Portkey don't name founders on their own pages.
- Wikipedia's API returns 403 without contact info in the User-Agent; we don't add personal info, and it isn't
  needed.
- Heredocs in Git Bash mangle backslashes and `\x` escapes inside Python strings: edit escape-heavy code with
  the editor, not with `python - <<EOF` replacements.

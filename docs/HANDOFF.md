# Handoff: read this first when resuming on any machine

Overlap is the Proofr take-home: an AI cold-outreach tool for Indian startups (reference: mpped.com). A user adds
their CV, gets founders ranked with reasons, opens a sourced dossier, gets a personalised email that is checked
against facts, edits it, sends a **test** to their own inbox only, and tracks outreach.

Deadline: **Mon 7 Dec 2026, 6 PM IST** (internal target 4 PM). Remote: `github.com/Ujjwaljain16/overlap`
(private), branch `main`. The single-user local app as it was before the v3 work is tagged **`v2-local`**.

**Live:** app https://overlap-jade.vercel.app · API https://overlap-api-tmdw.onrender.com/api/health.
**Now (6 Dec):** hosted multi-user app is live and click-tested with a demo session; reviewer pieces done
(README, screenshots, one-click sample profile, keep-awake). Email discovery v2 is merged (DNS, grievance pages, Gravatar, Hacker News, Internet Archive: 8 → 38
founders above "domain OK"; see "Done on 6 Dec"). **Deploy note:** before this merge, a Brevo test send through
the API failed the `deliveries.transport` CHECK (only capture/smtp); the fix migrates the table on startup
(Render redeploys on every push). On startup `refresh_shared_data()` also brings a deployed database's redacted
email summaries and founder names in step with the committed files, so a new discovery run reaches the hosted
app by pushing `data/email_summaries.json`.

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

Checks (from `backend/`): `.venv\Scripts\python -m pytest -q` (166 on SQLite; the 2 Postgres isolation tests are skipped without `TEST_DATABASE_URL`), `.venv\Scripts\ruff check .`.
From `frontend/`: `npx tsc -b`, `npx oxlint src`, `npm run build`.

The API tests and the two-account isolation test can also run against Postgres: set `TEST_DATABASE_URL` (same
form as `DATABASE_URL`) and run `pytest tests/test_isolation.py tests/test_api.py`. They use a separate
`overlap_test` schema (`?schema=overlap_test`, our own URL option), seeded on first use, with the user's tables
emptied before each test, so they never touch the real `public` tables.

### Environment variables (`.env` at the repo root; see `.env.example`)
| Variable | Default | Purpose |
|---|---|---|
| `TEST_INBOX` | you@example.com | The only address the app ever sends to |
| `MAIL_TRANSPORT` | capture | `capture` (stored in the app's outbox), `smtp` (local), or `brevo` (hosted) |
| `SMTP_HOST/PORT/USER/PASSWORD` | gmail, 465 | Real test sends in local runs |
| `MAIL_FROM` (or `SMTP_FROM`), `BREVO_API_KEY` | — | From address (a Brevo-verified sender for `brevo`) and the Brevo key |
| `LLM_PROVIDER` | `groq` if `GROQ_API_KEY` is set, else `none` | `groq`, `ollama` or `none` (template only) |
| `GROQ_API_KEY` | — | Groq key (free tier). Only in `.env` / host env |
| `LLM_MODEL`, `LLM_BASE_URL`, `LLM_TIMEOUT_S` | `openai/gpt-oss-20b`, Groq URL, 30 | Overrides |
| `AI_DAILY_LIMIT` | 800 | Global model calls per UTC day; past it, the template is used and says so |
| `AI_USER_DAILY_LIMIT`, `AI_DEMO_DAILY_LIMIT` | 30, 10 | Hosted only: model calls per user per UTC day (demo sessions get less) |
| `SEND_USER_DAILY_LIMIT` | 10 | Hosted only: real test emails per user per UTC day; past it, they stay in the outbox |
| `DB_BACKEND` | sqlite | `sqlite` (local file) or `postgres` (uses `DATABASE_URL`) |
| `DATABASE_URL` | — | Supabase **session pooler** URL (IPv4, port 5432). The direct `db.<ref>.supabase.co` host is IPv6-only and unreachable from this laptop and from Render |
| `TEST_DATABASE_URL` | — | Runs `tests/test_api.py` against Postgres in schema `overlap_test` |
| `HUNTER_API_KEY` | — | Hunter free tier, for the E10 benchmark only |
| `AUTH_MODE` | none | `none` (one local user) or `supabase` (signed-in users; requires `DB_BACKEND=postgres`) |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | — | Project URL and public anon key; the key is used only for the server-side user lookup |
| frontend `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_BASE` | — | In `frontend/.env.local` (see `frontend/.env.example`); unset = local app, no sign-in |
| `OVERLAP_DB` | data/overlap.db | SQLite file |
| `CORS_ORIGIN` | localhost:5173, 127.0.0.1:5173 | Comma-separated sites allowed to call the API (add the hosted frontend) |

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
- Prefill (`extract_contact`): the proposal carries `suggested` name, email and city read from the CV header
  (a name-shaped line in the first three, the first email, a known Indian city; "Bangalore" → Bengaluru), and
  the form fills those plus interests only where they are still blank. Roles, sectors, stages and the one-line
  headline are preferences, never guessed.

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
  - run 2 (both models, stricter checker): about 1 in 7 passed emails still had an unsupported claim;
    3 more rules added ("At Microsoft I have worked with…", "my enthusiasm for…", "shaping the…"). Invented
    detail inside a grounded clause remains the main risk; the user reviews every draft.

### Founder email discovery (`pipeline/emails.py`, `pipeline/email_report.py`)
- **Sources, in order:**
  - **Official pages:** up to 20 (home, about, team, contact, careers, privacy, terms, legal, grievance, press,
    security.txt, plus matching links).
  - **The company's own DNS:** `dns_addresses()` reads DMARC rua/ruf in `_dmarc.<domain>` TXT and the SOA rname.
  - **MX:** retried on timeout.
  - **Gravatar:** `confirm_registered()` hashes up to 6 candidates (SHA-256, `d=404`) through
    `Fetcher.get_api`; `gravatar.com` is in `API_ALLOWLIST`.
  - **Hacker News:** `hn_addresses()` queries the Algolia API (comments and stories mentioning the domain);
    keeps post URL, `posted` date and the surrounding text.
  - **Internet Archive:** `wayback_addresses()` reads CDX, takes the oldest snapshot of up to 4 team/about/
    contact paths (`WAYBACK_PATH_RE`), skips paths today's robots.txt disallows. `web.archive.org` gets 1.5 s
    spacing and a 45 s timeout (`HOST_TIMEOUT_S`); it is flaky (503 "Temporarily Offline" seen) and degrades
    to no hits.
  - **Identity:** `context_of()` keeps ~300 chars around each address (also for `[at]` forms);
    `identity_of()` → `name_beside` / `named_founder` / `convention_only`, stored in evidence and summary.
    Context never leaves the local DB (stripped from the stored source).
- **Matching:** addresses from text, `mailto:`, Cloudflare and `name [at] domain` forms, kept only on the company
  domain, `+tags` dropped. A founder match by convention reveals the convention for co-founders.
  `convention_hint()` orders guesses from unnamed staff addresses (the label stays domain OK).
  `founders@`/`ceo@` is stored as `shared_inbox` in the summary.
- **Levels:** published › registered › pattern supported › domain OK (mailbox unknown) › no mail routing ›
  unknown. `registered` lives only in `best_label` and the candidate's evidence (`registered: gravatar`). The
  `pattern` column keeps its old CHECK values, so no migration is needed.
- **Safety:** no SMTP probing, nothing sent. Addresses stay in the local DB; `data/email_summaries.json`
  (committed) has redacted forms only.
- **Running:** companies run in parallel (`WORKERS = 8`); `Fetcher._throttle` holds a per-host lock, so each site
  still sees one request a second (`HOST_INTERVAL_S` gives gravatar.com 0.2 s).
- **Last cold run (6 Dec, all 90 companies / 204 founders):**
  - 3,774 requests, 270 DNS lookups, 566 s;
  - published 20 (DMARC 7, HN 6, page 5, archive 1, SOA 1), registered 5, pattern supported 13, domain OK
    164, no mail 2, unknown 0;
  - all hand-checked. The hand check lives in `docs/EMAIL_HAND_CHECK.md` and `email_report.py` splices it into
    every regenerated report, so reruns keep it; update it by hand when new matches appear.
- **Guess accuracy:** `python -m scripts.email_guess_eval` (EXPERIMENTS E12): top-1 18/20 published, 5/5
  registered.
- **Weekly refresh:** `.github/workflows/email-refresh.yml` (Mondays 01:30 UTC + manual): seeds the DB from the
  snapshot, runs `pipeline.emails --cold`, gates with `scripts.check_email_export` (no full address; evidence
  count may not drop by more than a third), commits `email_summaries.json` + `EMAIL_REPORT.md` as
  overlap-refresh-bot. Render redeploys on that commit and `refresh_shared_data()` syncs the hosted DB. It has
  not run on GitHub yet; trigger it once from the Actions tab to confirm.
- **Rejected sources (E8):**
  - RDAP: privacy proxies.
  - keys.openpgp.org: 429s, no hits.
  - GitHub commit emails: GitHub's AUP forbids this use.
  - foundersemail.xyz: NXDOMAIN; .com unresponsive.
  - Common Crawl (duplicates the archive), arXiv and podcast search (0 hits), MCA open data (no email column;
    portal captcha), PyPI/npm (terms not checked).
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
- `schema_pg.sql` mirrors `schema.sql` (keep them in step). RLS is on for every table; Supabase's API roles
  (anon, authenticated) get no policies, so its auto-generated REST API exposes nothing.
- **Per user.** profile, profile_facts, drafts, deliveries, outreach, events, settings and ai_calls carry
  `user_id`; unique keys are per user (one draft per user and founder; profile keyed by user). App SQL doesn't
  filter by user: on Postgres every request borrows a pooled connection, `SET ROLE overlap_app` (no
  BYPASSRLS, no login) and `set_config('app.user_id', …)`; `user_id` defaults to that setting and the
  `own_rows` policy shows and accepts only that user's rows. Shared startup tables are read-only for the role.
  The pool resets role and user on return. An empty or missing user id means no rows and no inserts (a reset
  setting reads as '' not NULL, hence `nullif`). Checked by hand on Supabase as two users (read, update,
  insert-as-other, write shared data, no-user insert: all refused) and by `tests/test_isolation.py`.
- On SQLite there is one user, `'local'`. Older single-user databases are migrated on start (tables recreated
  with `user_id = 'local'`, rows and ids kept; `tests/test_db.py`).
- Supabase project: ref `npkefttksrcxznzwtvrj`, region **ap-northeast-1 (Tokyo)**, Postgres 17.12, reached via
  the session pooler. Tokyo adds ~100 ms+ per round trip from India; host the API in Render's Singapore region.
- The `public` schema holds the dataset (90 companies, 204 founders, 847 facts).

### Sign-in (`app/auth.py`, `frontend/src/auth.ts`, `frontend/src/pages/SignIn.tsx`)
- `AUTH_MODE=supabase`: every route except `/api/health` needs `Authorization: Bearer <Supabase access token>`.
  Tokens are verified against the project's JWKS (ES256 here): signature, expiry, audience `authenticated`,
  issuer `<SUPABASE_URL>/auth/v1`. Anonymous (demo) sessions are flagged by `is_anonymous`.
- Frontend (only when `VITE_SUPABASE_*` are set): sign-in screen with "Continue with Google" and "Try it
  without an account" (anonymous session); sidebar shows the account, "Save with Google" for demo sessions
  (`linkIdentity`) and sign out. The landing page stays public. API calls carry the token; the .eml export is a
  fetch + blob download because a plain link can't send it.
- OAuth returns to the bare app URL (no `#page`): Supabase appends `#access_token=…`, and a second fragment
  left the session unread. The page to open after sign-in is kept in `sessionStorage` instead.
- `SUPABASE_ANON_KEY` / `VITE_SUPABASE_ANON_KEY` hold the project's publishable key (`sb_publishable_…`;
  Supabase's replacement for the legacy anon JWT, which retires in 2027). Never the secret key.
- **Who gets a test email** (`recipient_for`): locally `TEST_INBOX`. Hosted: the server calls
  `GET <SUPABASE_URL>/auth/v1/user` with the user's token and uses the email only if `email_confirmed_at` is set
  and the id matches. Demo sessions, unconfirmed emails, lookup errors and network failures keep the email in
  the outbox (transport forced to `capture`), and the reason is shown. Never a token claim, never a founder.
- **Transports** (`app/mailer.py`): `capture`, `smtp`, and `brevo` (`POST https://api.brevo.com/v3/smtp/email`
  with the `api-key` header; 201/202 = delivered, 4xx = failed with Brevo's message, a lost reply or 5xx =
  unknown, never retried). Render's free tier blocks ports 25/465/587, so hosted sends must use `brevo`.

### Sending and outreach
Recipient decided server-side (see Sign-in); `[TEST]` subject, intended-recipient header and note; transports
capture/smtp; idempotency key reserved before sending; ambiguous SMTP failures recorded as `unknown`, never
retried. Outreach states drafted → sent → replied / no_reply → call_booked → closed, labelled simulated, with
notes, follow-up dates and a timeline. Test delivery never changes outreach status.

### Frontend (`frontend/src`)
React 19 + Vite + TS, plain CSS, hash routes: landing (`#`), get-started (`#start`), Background, Discover
(table + dossier with signals, sources, email evidence), Messages (editor, facts used, origin label, test
send, outbox), Outreach (funnel, statuses, timeline), Data (coverage). Uploads accept PDF/DOCX/TXT.
Onboarding has **Try a sample profile**: it pastes an invented CV (`SAMPLE_CV` in `pages/Start.tsx`, the same
Asha Verma persona the tests use) and preselects AI + developer tools, early stage, so a reviewer sees ranked
founders and a draft without sharing a CV.

**Screenshots** (`docs/screenshots/`, used by the README) were taken from a local single-user run on a
throwaway database: start the API with `DB_BACKEND=sqlite AUTH_MODE=none OVERLAP_DB=<tmp>.db`, move
`frontend/.env.local` aside so the app runs without sign-in (in PowerShell, setting a variable to "" deletes it,
so Vite would still read the file), load the sample profile through the API, create a few drafts, then
`msedge --headless=new --window-size=1440,900 --virtual-time-budget=15000 --screenshot=<file> <url#route>`.
Put `.env.local` back afterwards.

### API (all under `/api`)
`GET|PUT|DELETE profile`, `POST profile/cv` (multipart `file`), `POST profile/text`,
`GET people?alpha=&sector=&stage=&q=&contacted=`, `GET people/{id}`, `POST drafts`, `POST drafts/bulk`,
`GET drafts`, `GET|PATCH drafts/{id}`, `POST drafts/{id}/regenerate`, `POST drafts/{id}/test-send`,
`GET drafts/{id}/eml`, `GET outbox`, `GET outreach`, `POST outreach/{pid}/status`, `PATCH outreach/{pid}`,
`GET events?person_id=`, `GET transitions`, `GET data/coverage`, `GET companies`, `GET|PUT settings`,
`GET health` (includes the active AI model).

## Submission track (decided 5 Dec)
Submit as the **local app** (GitHub + README setup; the brief allows it), with the hosted app (Live, above) as
a bonus for reviewers; everything below under "production-ready" is optional after the deadline.

Done for submission on 5 Dec:
- Guided onboarding at `#start` (4 steps: CV → what you want → about you → check facts), Mapped-style flow in
  our own look. Post-OAuth lands on `#start`.
- Discover: "What connects you" chips (`connections` on `/people` rows and the dossier, shared ties first),
  "Your next 10" strip with one-click drafting, 25-row paging, floating selection bar; dossier shows chips,
  angles, then a collapsible "Why this rank?".
- Messages: review queue ("Draft N of M", previous / skip, "I sent it, next" sets status `sent`).
- Email copy: project descriptions cut at clause boundaries, readable tag/sector labels, talking points as
  sentences; "APIs" removed from stack topics (E6 rerun).
- Email discovery over all 90 companies; redacted summaries exported to `data/email_summaries.json` (committed)
  and seeded by `pipeline.build`. Fixed a crash when two conventions give the same address ("Aakash N S").
- README at the repo root; METHODOLOGY numbers refreshed; `docs/SUBMISSION.md` has the Tally answers.

Done on 6 Dec:
- Email discovery v2 (above): 8 → 30 founders above "domain OK"; parallel run 1,370 s → 372 s. E8 in
  EXPERIMENTS; METHODOLOGY §3/§7/§8, SUBMISSION, README and EMAIL_REPORT updated.
- Round 2 (evening): Hacker News + Internet Archive sources, identity check, 30 → 38 (E8 round 2); guess
  accuracy (E12); weekly refresh Action; dossier shows source link + date, identity and a **best route** line;
  Outreach page drafts a **follow-up nudge** (`GET /api/outreach/{id}/nudge`, only for status `sent`).
- Dossier email section says where the evidence came from (page, DMARC, SOA, Gravatar), the staff convention
  hint and a shared founders' inbox; Data page uses readable labels.
- Fixes from a full live browser run:
  - removing an interest on the check step also drops it from "Outside work";
  - duplicate and lowercase chips;
  - "a final-year CS student" / "an SDE internship";
  - subjects no longer claim "Kubernetes engineer" or "Built Kubernetes";
  - "Your next 10" is one founder per company;
  - "sent" sets a 5-day follow-up, and a reply clears it;
  - status menus in pipeline order;
  - the draft list shows the real status;
  - the test outbox shows the decoded message;
  - no "hand-curated" claim for imported companies;
  - the founders table fits phones;
  - import normalises ALL-CAPS/lowercase names.
- **Bug:** `MAIL_TRANSPORT=brevo` test sends failed the deliveries CHECK (only capture/smtp). Both schemas now
  allow brevo; `_widen_transport_check()` rebuilds old SQLite tables keeping rows; Postgres re-adds the
  constraint on startup.

## What's left to be production-ready end to end

### Needs you (accounts and keys; nothing goes in chat or git)
1. ~~Groq API key~~ done (in `.env`). ~~Hunter key~~ done (in `.env`).
2. ~~Supabase project~~ created (Tokyo; session pooler URL in `.env`). ~~Keys~~ in `.env` and
   `frontend/.env.local`; Google and anonymous sign-ins are on (checked via `/auth/v1/settings`).
   **Reset the database password**: the first one was pasted into a chat. Still to check in the dashboard:
   manual linking on (for "Save with Google"), and the hosted URL in redirect URLs once deployed.
   The project's MCP server is configured in `.mcp.json` but needs `/mcp` → Authenticate in a terminal.
3. ~~Google OAuth client~~ done and added to Supabase Auth.
4. ~~**Hosting**~~ live: API https://overlap-api-tmdw.onrender.com (Render), app https://overlap-jade.vercel.app
   (Vercel); `CORS_ORIGIN` and Supabase Site/Redirect URLs point at the Vercel URL. How it was set up: API on Render from `render.yaml` (New → Blueprint; Singapore, free plan, Python 3.11.9; enter
   the `sync: false` secrets in the dashboard). Frontend on Vercel or Cloudflare Pages: root `frontend`, build
   `npm run build`, output `dist`, env `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_BASE` = the
   Render URL. Then put the frontend URL in Render's `CORS_ORIGIN` and in Supabase's redirect URLs.
   Free web services sleep after 15 idle minutes and take about a minute to wake.
5. **Brevo** account with a verified sender and an API key (both in Brevo's account settings):
   `BREVO_API_KEY` and `MAIL_FROM` go in Render's dashboard, never in git.
6. **Cloudflare account** for Workers AI embeddings (bge-small).
7. Demo video, the Methodology Google Doc (9 headings), the Tally submission, repo visibility / reviewer access.

### Engineering, in order (PLAN_V3 §9)
1. ~~E7~~ done: 20B and 120B both hand-checked (EXPERIMENTS E7 run 2); 20B stays the default. Left: E9, CV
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
6. ~~Postgres + multi-user~~ done (see Database). ~~Auth~~ done in code and tests (see Sign-in).
7. **Sign-in end to end:** Google sign-in worked locally. On the live site (2026-12-06), a demo session went
   through: CV paste (13 facts, prefill), onboarding, ranking (204 founders), an AI draft that passed the
   checker (2 attempts, 4.9 s), a test send kept in the outbox with the demo reason, delete account (rows gone,
   Supabase Auth user gone: lookup 403), sign out. Live API checks: health ok, unsigned and forged tokens get
   401, CORS allows only the Vercel URL. Still to do on the live site: Google sign-in, a test send to the
   confirmed email (Brevo delivery to the inbox was proven separately), save demo with Google, two browsers.
8. **Sending + quotas:** ~~Brevo HTTPS transport~~ done: tests mock the API, and one real send through `deliver()` was accepted by Brevo (sender: the account's verified Gmail; a freemail From may land in spam). In `.env` the first occurrence of a key wins, so comment out an old `MAIL_TRANSPORT` line rather than adding a second.
   ~~Per-user daily limits~~ done: AI calls (`llm.for_user`, counted from the user's own `ai_calls` rows; demo
   sessions get fewer) and real test emails (counted from their own deliveries; past the limit the email stays
   in the outbox with the reason). ~~Delete account~~ done (`DELETE /api/account`, sidebar button): removes the
   user's rows, unlinks their usage counters (`user_id = 'deleted'`), then deletes the `auth.users` row through
   the owner connection. Left: a global cap on real sends (deliveries are hidden from other users by RLS, so it
   needs a shared counter), per-user AI caches.
9. **Deploy:** ~~Render blueprint~~ and ~~multi-site CORS~~ done (a clean `pip install -r requirements.txt` +
   the blueprint's start command was run locally against Supabase). ~~GitHub Actions~~ done
   (`.github/workflows/ci.yml`: ruff + pytest on 3.11; npm ci, oxlint, tsc + vite build on Node 22).
   ~~Deploy~~ done (see Hosting). Left: keep-alive ping, a smoke script against the public URL.
10. ~~Copy that becomes untrue when hosted~~ done: the landing FAQ, the pricing card and the get-started note
    switch on `authEnabled` (hosted: stored in your account, CV text sent once to Groq to read it, daily AI
    allowance, Delete account). Left: a separate privacy page and a demo banner, if time allows.
11. **Hardening + E2E:** rate limits, logs without CV/email text, error states, full click-through on the
    hosted URL with two accounts, a fresh-clone `docker compose up` test (the local fallback submission).
12. **Docs:** ~~README~~ done (live links, one-minute tryout, screenshots, architecture diagram, setup,
    settings, deploy, checks, layout, limits). ~~Keep-awake~~ done (`.github/workflows/keep-awake.yml` pings
    `/api/health` every 10 minutes). Left: METHODOLOGY as a Google Doc (9 headings), demo video, Tally
    (answers in SUBMISSION.md); refresh the README's email section numbers if email discovery v2 changes them.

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

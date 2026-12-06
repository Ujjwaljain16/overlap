# Overlap

*Find the right founders. Start conversations worth having.*

[![ci](https://github.com/Ujjwaljain16/overlap/actions/workflows/ci.yml/badge.svg)](https://github.com/Ujjwaljain16/overlap/actions/workflows/ci.yml)

**Live app: https://overlap-jade.vercel.app** · API health: https://overlap-api-tmdw.onrender.com/api/health

Overlap helps a student or early-career engineer write to founders of Indian startups (AI, developer tools, B2B
SaaS, fintech). Add your CV and Overlap ranks **204 founders across 90 startups** by **career fit** (does the
company match what you want?) and **shared background** (what do you genuinely have in common?), shows a
sourced dossier for each, and drafts a short email built only from facts it can point to. You edit it, send a
**test to your own inbox**, and track the conversation.

It never emails a founder. The server decides the recipient of every send, and it is always you.

![Founders ranked for a sample profile, with the reasons each one connects](docs/screenshots/discover.png)

---

## Try it in one minute

1. Open **https://overlap-jade.vercel.app** and click **Get started**.
2. Choose **Try it without an account** (a private demo session), or **Continue with Google**.
3. Click **Try a sample profile**. It reads an invented CV (Asha Verma, IIT Delhi, ex-Razorpay intern) and
   picks AI + developer tools, early stage. Or drop your own CV (PDF, Word or text).
4. Check the facts Overlap read → **See founders ranked for you** → open a founder → **Open draft**.
5. In **Messages**, edit the draft and **Send test to my inbox**. Signed in with Google, it arrives in your
   Gmail as `[TEST] …`. In a demo session it stays in the app's outbox.
6. **Delete account** (sidebar) removes everything, including the sign-in.

The API runs on Render's free plan. A scheduled job keeps it awake; if it was asleep, the first request takes
about a minute.

## Where to look

| You want | Go to |
|---|---|
| The approach, data, email finding, matching, costs, limits (the 9 sections) | [docs/METHODOLOGY.md](docs/METHODOLOGY.md) |
| Founder email discovery on the real sample, per company (redacted) | [docs/EMAIL_REPORT.md](docs/EMAIL_REPORT.md) |
| Every measured decision (sources tried and dropped, ranking quality, AI model choice) | [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) |
| How each published email match was checked by hand | [docs/EMAIL_HAND_CHECK.md](docs/EMAIL_HAND_CHECK.md) |

## What it does

**1. Reads your CV, and shows its working.** PDF, Word or pasted text, with awkward layouts handled (two
columns, letter-spaced headings, LinkedIn exports). Every fact (college, employer, project, skill, interest)
carries the exact line it came from, and nothing is used until you confirm it. Name, email, city and interests
prefill the form.

![Onboarding: each fact shows the CV line it came from](docs/screenshots/start.png)

**2. Ranks founders with two scores kept apart.** Career fit (sector, stage, hiring, your skills against their
product) and shared background (same college, past employer, interests, city). A slider sets the balance.
Missing data counts as *unknown*, never as a mismatch, and each row says how many of nine signals are known.

**3. A dossier for every founder.** Angles for the email, each backed by a quote from your CV and a sourced
fact about them; background; company facts with their source type; email evidence; and "Why this rank?".

![Dossier: angles, each with your CV line and their sourced fact](docs/screenshots/dossier.png)

**4. Emails that can't invent things.** GPT-OSS 20B (on Groq) writes the draft as structured JSON, where every
sentence lists the fact ids it uses. A checker then rejects the draft if it cites a fact that doesn't exist,
names anything not in the cited facts, or claims shared history, praise or expertise the facts don't support.
One retry with the errors; if it still fails, a deterministic template is used, and the UI says which you got.

![An AI draft, labelled, with the facts behind every sentence below it](docs/screenshots/messages.png)

**5. Safe sending and tracking.** Test sends go only to your own confirmed email (or the outbox). Statuses
(drafted → sent → replied → call booked), notes, follow-up dates and a timeline per founder.

## What's different

- **Every claim is traceable.** 847 facts about companies and founders, each linked to a source page with a
  retrieval date; every email sentence lists the facts it uses.
- **The AI is checked, not trusted.** The checker was built from reading real failures: 30 persona × founder
  pairs, every passing email read by hand, rules added for each pattern that got through. It cut unsupported
  claims in passing emails from about 10 in 24 to about 1 in 7 (EXPERIMENTS E7).
- **Honest email evidence.** Each founder's email gets a label for the strongest evidence that exists
  (published, pattern supported, domain OK, no mail routing, unknown) and says what that does *not* prove.
- **Safety by construction.** The recipient is fixed on the server from the signed-in user's confirmed email;
  a founder's address is never a recipient. Row-level security keeps each user's data their own.
- **Measured, not assumed.** Sources were tried and dropped on evidence (Wikidata, Wikipedia, Startup India);
  model choice (20B vs 120B) was decided on hand-checked output, not vibes.

## Founder email discovery

Founders rarely publish their address on the website, but their company's own infrastructure gives it away.
For each company, with no paid tools, nothing sent and no mailbox probing:
- **Official pages** (up to 20): home, about, team, contact, careers, privacy, terms, legal, press,
  `security.txt` and the **Grievance Officer** notice India's IT Rules require.
- **The company's own DNS:** the **DMARC** report mailbox (`_dmarc.<domain>`), the SOA contact, and MX.
- **Gravatar:** the top guesses are hashed and looked up. Gravatar only shows an avatar for an address its
  owner verified, so a hit proves the mailbox is real.
- **Hacker News:** founders' own posts ("email me at …" in *Who is hiring?* threads), via HN's official API.
- **The company's own past pages:** the Internet Archive's oldest copies of its team and contact pages.

Addresses are matched to founders by naming convention (one co-founder's address reveals it for the rest).
Each founder gets the strongest honest label:
- published
- registered
- pattern supported
- domain OK
- no mail routing

**On all 204 founders, evidence above "domain OK" went from 8 (pages only) to 38 (19%)**: DMARC records found 7
founders and founders' own Hacker News posts 6. Each match says how firmly it is tied to the person (full name
beside it, first name plus a founder title, or naming convention only), and our first guess is right for 18 of
20 founders whose real address we know. A cold run takes under 10 minutes (8 companies in parallel, each site
still at one request a second), and a weekly GitHub Action keeps the redacted dataset fresh.

Details, the hand check and the cost per 1,000 founders are in [docs/EMAIL_REPORT.md](docs/EMAIL_REPORT.md),
METHODOLOGY §3 and §7, and EXPERIMENTS E8. Full addresses stay in the local, gitignored database; the repo
shows redacted forms only (`p•••@signoz.io`).

## Architecture

```mermaid
flowchart LR
  subgraph Browser
    W[React app<br/>Vercel]
  end
  W -- "Google or demo sign-in" --> SA[Supabase Auth]
  W -- "API calls + session token" --> API[FastAPI<br/>Render, Singapore]
  API -- "verify token (JWKS)" --> SA
  API -- "SET ROLE overlap_app<br/>row-level security" --> DB[(Supabase Postgres)]
  API -- "structured JSON, then the fact checker" --> LLM[Groq<br/>GPT-OSS 20B]
  API -- "HTTPS, to the user's own address only" --> MAIL[Brevo]
  PIPE[Offline pipeline<br/>datasets, curation, email discovery] -- "snapshot: startups.json" --> DB
```

- **Two modes, one codebase.** Locally: SQLite, one user, no keys needed. Hosted (`DB_BACKEND=postgres`,
  `AUTH_MODE=supabase`): every request carries a Supabase session; the API verifies it, then runs as a
  restricted database role with the user's id set, so Postgres row-level security returns only their rows.
  Shared data (companies, founders, facts) is read-only to that role.
- **SQL written once.** The app's SQL is SQLite-dialect; a thin adapter translates it for Postgres (`?` →
  `%s`, `INSERT OR IGNORE`, `RETURNING id`).
- **Limits.** Per user per day: 30 AI calls (10 for demo sessions) and 10 real test emails, on top of a global
  AI ceiling. Past a limit, drafts fall back to the template and emails stay in the outbox, with the reason shown.

## Run it locally

Needs **Python 3.11+** and **Node 22+**. No account or API key: without a key, emails use the deterministic
template, and test emails stay in the app's own outbox.

```bash
git clone https://github.com/Ujjwaljain16/overlap.git
cd overlap

# API (terminal 1)
cd backend
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt            # Windows: .venv\Scripts\pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn app.main:app --port 8000     # Windows: .venv\Scripts\python -m uvicorn app.main:app --port 8000

# App (terminal 2)
cd frontend
npm install
npm run dev                                              # http://127.0.0.1:5173 (proxies /api to :8000)
```

The first start builds `backend/data/overlap.db` from the committed snapshot (`backend/data/startups.json`) and
the redacted email evidence (`backend/data/email_summaries.json`). No network needed.

### Settings (optional)

Copy `.env.example` to `.env` at the repo root; everything has a working default. Keys go only in `.env`
(gitignored) or the host's environment, never in the repo.

| Setting | What it does |
|---|---|
| `LLM_PROVIDER=groq` + `GROQ_API_KEY` | AI-written emails with GPT-OSS 20B on Groq's free tier. `ollama` runs a local model instead. |
| `TEST_INBOX` | Local mode: where test emails go. |
| `MAIL_TRANSPORT` | `capture` (default, outbox only), `smtp` (+ `SMTP_*`, e.g. a Gmail app password), or `brevo` (+ `BREVO_API_KEY`, `MAIL_FROM`; HTTPS, for hosts that block SMTP). |
| `DB_BACKEND=postgres` + `DATABASE_URL` | Postgres instead of SQLite (Supabase session pooler URL). |
| `AUTH_MODE=supabase` + `SUPABASE_URL`, `SUPABASE_ANON_KEY` | Multi-user sign-in (needs Postgres). The frontend takes `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` in `frontend/.env.local`. |
| `AI_USER_DAILY_LIMIT`, `AI_DEMO_DAILY_LIMIT`, `SEND_USER_DAILY_LIMIT` | Hosted per-user daily limits (30, 10, 10). |
| `CORS_ORIGIN` | Sites allowed to call the API, comma separated. |

### Deploy your own

1. **Supabase:** create a project, turn on Google and anonymous sign-ins, and copy the **session pooler** URL
   (port 5432; the direct host is IPv6-only). The API creates its tables, the restricted `overlap_app` role and
   the row-level security policies on first start.
2. **Brevo:** verify a sender address and create an API key. Render's free tier blocks SMTP ports, so hosted
   sends go over Brevo's HTTPS API.
3. **API on Render:** New → Blueprint reads [render.yaml](render.yaml) (Singapore, free plan, Python 3.11.9)
   and asks for the secrets: `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `GROQ_API_KEY`,
   `BREVO_API_KEY`, `MAIL_FROM`, `CORS_ORIGIN`.
4. **Frontend on Vercel** (or any static host): root `frontend`, build `npm run build`, output `dist`, with
   `VITE_API_BASE` (the Render URL), `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`.
5. Put the frontend URL in Render's `CORS_ORIGIN` and in Supabase's Site URL and redirect URLs.

Free Render services sleep after 15 idle minutes; the `keep-awake` workflow pings `/api/health` every 10.

## Quality checks

On Windows, use `.venv\Scripts\` where these say `.venv/bin/`.

```bash
cd backend
.venv/bin/python -m pytest -q        # 171 tests on SQLite; 2 Postgres isolation tests need TEST_DATABASE_URL
.venv/bin/ruff check .
.venv/bin/python -m scripts.persona_eval    # ranking quality on three personas (EXPERIMENTS E6)
.venv/bin/python -m scripts.ai_eval         # AI email quality on 30 pairs (EXPERIMENTS E7; needs GROQ_API_KEY)

cd ../frontend
npm run lint && npm run build
```

CI runs ruff, pytest, lint and the build on every push. Against Supabase, the isolation tests (two users never
see each other's rows; deleting one account leaves the other intact) and the API suite pass as the restricted
database role the deployed app uses.

## Rebuild the data (optional)

The raw datasets are not in the repo. Download them only to re-run the importer or the source measurements:

```bash
mkdir -p backend/data/raw/contacts && cd backend/data/raw
curl -sSfLo startups_india.json https://raw.githubusercontent.com/yigitmeteozcan/startups/main/data/by-country/india.json
curl -sSfLo yc_companies_hf.csv https://huggingface.co/datasets/datahiveai/ycombinator-companies/resolve/main/yc-companies.csv
curl -sSfLo arthaive_funding.ts https://raw.githubusercontent.com/kunthive-Labs/Arthaive/main/data/funding-data.ts
curl -sSfLo awesome_india.md https://raw.githubusercontent.com/rshetye/AwesomeIndiaStartups/main/README.md
curl -sSfLo contacts/koushith_yc_all.csv https://raw.githubusercontent.com/Koushith/YC-startups/main/yc_funded_startups_all.csv
curl -sSfLo contacts/rummage_yc_s2024.csv https://huggingface.co/datasets/RummageLabs/ycombinator_s2024/resolve/main/yc_s2024.csv
```

Then:

```bash
cd backend
.venv/bin/python -m pipeline.build --seed     # rebuild the snapshot from curated + imported data
.venv/bin/python -m pipeline.emails --cold    # founder email discovery; writes docs/EMAIL_REPORT.md
.venv/bin/python -m scripts.email_guess_eval  # address-guess accuracy, leave-one-out (EXPERIMENTS E12)
.venv/bin/python -m scripts.hunter_compare 20  # free method vs Hunter (EXPERIMENTS E10; needs HUNTER_API_KEY)
```

## Repository layout

```
backend/
  app/        API: profile (CV → facts), people (ranking, dossier), drafts (AI + checker, template),
              outreach, auth (Supabase tokens), db (SQLite/Postgres), mailer (capture/smtp/brevo)
  pipeline/   offline: import datasets, curate, validate, build the snapshot, email discovery
  data/       curated/*.json (hand-researched), startups.json (snapshot), email_summaries.json (redacted)
  tests/      pytest, incl. awkward-CV fixtures, adversarial checker cases, Postgres isolation
  scripts/    persona_eval (ranking), ai_eval (AI email quality)
frontend/src/ pages: Landing, SignIn, Start (onboarding), Discover, Messages, Outreach, Data
docs/         METHODOLOGY, EMAIL_REPORT, EMAIL_HAND_CHECK, EXPERIMENTS, experiments/, screenshots
render.yaml   API deploy blueprint · .github/workflows: ci, keep-awake, email-refresh
```

## Stack and cost

React 19 + TypeScript (Vite) · FastAPI (Python 3.11) · SQLite locally, Supabase Postgres + Auth hosted ·
GPT-OSS 20B on Groq · Brevo for test emails · Render + Vercel. All free tiers: running cost today is ₹0.
Costs at scale, including email discovery per 1,000 founders, are in METHODOLOGY §7.

## Known limits

- 90 companies is a curated sample, not the whole ecosystem; imported founders often have thin backgrounds.
- The checker lowers the risk of an invented claim; it can't rule out invented detail inside a grounded clause.
  That's why every draft is reviewed before a test send.
- Ranking quality was measured on three invented personas with labels written by one person (EXPERIMENTS E6).
- Free tiers: Groq's per-minute token cap can push a draft to the template under load; Render sleeps when idle.

More in METHODOLOGY §8.

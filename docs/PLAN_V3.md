# Overlap: plan v3 (production)

v2 (`docs/PLAN.md`) built a working single-user local app where AI was an optional polish step. v3 makes it a
hosted, multi-user **AI outreach product**: models understand CVs and founder pages, match on meaning rather than
keywords, pick the reason to reach out, and write the email. Deterministic code keeps what it is good at:
validation, exact ties, security, sending rules and the fallback when a model is unavailable.
**v3 overrides v2 on deployment, auth, data layer, sending, CV extraction, matching and email generation.**
The curated, sourced dataset and the "never email a founder" rule are unchanged.

Status when this was written (5 Dec, evening): the whole flow works locally on SQLite with 44 backend tests, 5
app screens, a landing page and a get-started page. Deadline: **Mon 7 Dec, 6 PM IST** (internal 4 PM).

---

## 1. What "production ready" means here (definition of done)

1. **A public URL** that a reviewer can open and use in one click (demo), or sign in to with Google.
2. **Per-user isolation, enforced twice:** every query is scoped by user id in code, and Postgres row-level
   security refuses cross-user reads even if the code has a bug. Tests prove that user A can't see user B's data
   on every endpoint.
3. **Real authentication:** Supabase Auth with Google sign-in and anonymous demo sessions. The backend verifies
   every token (signature, issuer, audience, expiry). No endpoint that touches personal data works without one.
4. **Sending can't reach a founder:** the only possible recipient is the signed-in user's own verified email.
   Demo users get capture only. Every user has a daily send cap.
5. **One database engine everywhere** (Postgres): local, CI and production run the same SQL, with versioned
   migrations.
6. **Operable:** health and readiness checks, structured logs without personal data, CI that blocks a bad
   merge, deploys from `main`, a documented rollback, and a keep-alive so the free database doesn't pause before
   review.
7. **Privacy basics:** a privacy note, "delete my account and data", automatic cleanup of demo workspaces, and
   secrets only in host environment variables.
8. **Still reproducible from GitHub:** `docker compose up` gives a working local stack with no cloud accounts.
9. **AI is the core path, not an add-on:** CV understanding, semantic matching, outreach reasoning and email
   writing go through models first. Every model output is checked against evidence before the user sees it, and
   every AI step has a measured evaluation and a deterministic fallback (§12).

## 2. Architecture

```
 Browser
   │  static app (landing, get-started, 5 screens)          Supabase Auth
   │  supabase-js: Google sign-in / anonymous sign-in  ───► (Google OAuth, anonymous, identity linking)
   │  Authorization: Bearer <Supabase access token>
   ▼
 Static host (always on, no cold start)       ── /api/* ──►  FastAPI container (free tier, may sleep)
                                                               │  verify JWT via Supabase JWKS
                                                               │  per-request: SET LOCAL role + jwt claims (RLS)
                                                               ▼
                                                    Supabase Postgres (schema "app", not exposed to the Data API)
                                                    SMTP (project mailbox) → only the user's verified email
 GitHub Actions: lint + tests (Postgres service) + build on every push · daily keep-alive ping · weekly demo cleanup
```

**Why these pieces**
| Choice | Why | Rejected |
|---|---|---|
| Supabase Postgres + Auth | One free project gives a managed DB, Google OAuth, anonymous users and identity linking. RLS works with its JWT claims. | Firebase (no SQL, rewrite of every query); our own OAuth (more security surface) |
| App tables in schema `app` | Supabase exposes `public` through its auto REST API. Keeping our tables out of it leaves the backend as the only path to the data. | Tables in `public` with RLS only (a second, unreviewed path to the data) |
| FastAPI connects directly with `psycopg` 3 + pool | Keeps the existing SQL and services. RLS still applies through `SET LOCAL ROLE authenticated` and `request.jwt.claims` per transaction. | ORM (rewrite for no gain) |
| Static frontend on a separate host | The landing page loads instantly even while a free API container is asleep. The app shows "starting server…" instead of a blank page. | Serving the SPA from the API container (cold start hits the landing page) |
| Plain SQL migrations + a tiny runner | ~10 tables, readable, runs at startup under an advisory lock. | Alembic (heavier than needed) |
| SMTP from a project mailbox | Free, no user mailbox permissions. The recipient is the user's own verified address. | Gmail OAuth `gmail.send` (sensitive scope: Google's unverified-app warning until review, and access to the user's mailbox) |

**Hosting: decide on the day after checking each provider's current pricing page.** Free tiers change often,
and third-party write-ups disagree:
- API container: Render free web service (sleeps when idle, so expect a slow first request) or Koyeb free
  instance (512 MB). Fly.io no longer has a free tier for new organisations.
- Static app: Cloudflare Pages, Vercel or Netlify. All have a free static tier. Needs SPA fallback to
  `index.html`.
- Database/Auth: Supabase Free. Two active projects, 0.5 GB per project, and projects with too little activity
  over a week are paused (warning email first). Mitigation: a daily GitHub Actions ping to `/readyz`, which runs a
  real query, plus opening the dashboard before review.

## 3. Data model changes (migration `001_init.sql`)

Shared, read-only reference data (seeded from `startups.json`, unchanged shape):
`sources, companies, people, facts, fact_sources, email_findings, email_summaries`.

Per-user data: every table gets `user_id uuid not null references auth.users(id) on delete cascade`:
| Table | Key / constraint changes |
|---|---|
| `users` (new) | `id uuid pk = auth.users.id`, `email`, `email_verified`, `is_anonymous`, `created_at`, `last_seen_at` |
| `profile` | pk `user_id` (was the singleton `id = 1`) |
| `profile_facts` | `user_id` + index |
| `drafts` | `unique (user_id, person_id)` |
| `deliveries` | `user_id`; `idempotency_key` unique **per user** |
| `outreach` | pk `(user_id, person_id)` |
| `events` | `user_id` + index `(user_id, person_id)` |
| `user_settings` (was `settings`) | pk `(user_id, key)` |
| `send_quota` (new) | `(user_id, day)`, count. Enforced in the same transaction as the delivery reservation |

**RLS:** enable it on every per-user table with `using (user_id = auth.uid())` / `with check (...)` for the
`authenticated` role. Reference tables get a read-only `select` policy. The backend's DB role has no
`BYPASSRLS`. A separate migration-only role owns the schema.

**Retention:** anonymous users and their data are deleted after 7 days without activity (weekly job). Account
deletion removes the auth user through the Supabase admin API, and the cascade removes everything else.

## 4. Auth flow

- **Get started page:** "Continue with Google" and "Try the demo (no sign-in)". Demo = `signInAnonymously()`.
- **Upgrade:** a demo banner "Save your work: continue with Google" calls `linkIdentity({provider: 'google'})`,
  so the same user id keeps its data. This needs manual linking enabled in Supabase.
- **Backend dependency `current_user`:** verify the token against the project JWKS (asymmetric signing keys).
  Fall back to the legacy HS256 secret only if the project still uses it; decide during setup. Check `iss`,
  `aud = authenticated`, `exp`, then upsert into `users`. Read `is_anonymous` and the verified email from the
  claims.
- **Local development:** `AUTH_MODE=dev` gives a fixed dev user, allowed only when `ENV=development` and
  bound to 127.0.0.1. **Startup refuses `AUTH_MODE=dev` when `ENV=production`.**
- **Abuse:** Supabase limits anonymous sign-ins per IP (default 30/hour, configurable). Cloudflare Turnstile on
  anonymous sign-in is the recommended next step (free) if time allows. Per-user API rate limits are below.

## 5. Sending (supersedes v2 §7.1 where they differ)

- **Recipient:** Google users → their verified email from the token (`email_verified` must be true). Demo
  users → capture only (stored in their test outbox). There is still no recipient field in any API.
- **Transport:** `capture` always available. `smtp` from one project mailbox (an app password stored as a host
  secret). The provider is chosen at deploy time.
- **Limits:** 10 real test sends per user per day, plus a global daily cap well under the mailbox's limit.
  Exceeding either returns 429 with a clear message and records nothing as sent.
- **Unchanged:** per-user idempotency keys, `[TEST]` subject, the intended-recipient note in the body, a failed
  or ambiguous result is never retried automatically, and test delivery ≠ outreach status.

## 6. Security checklist (new or changed)

- Token verification on every personal-data route. Public routes are only `/healthz`, `/readyz`, `/api/data/*`
  and `/api/companies`, which are reference data.
- RLS as the second line. A test runs a cross-user query through the app's DB role and expects zero rows.
- CORS: exact production origin plus the local dev origin only.
- Rate limits (in process, single instance): 60 req/min per user, uploads 10/hour, draft generation 100/hour,
  sends as in §5.
- Uploads: same limits as v2 (5 MB, `%PDF`, 6 pages, 60k characters). CV text is stored in the user's row only.
- Security headers on the static host: CSP (self plus the Supabase origin), HSTS, `X-Content-Type-Options`,
  `Referrer-Policy`, `frame-ancestors 'none'`.
- Secrets live only in host environment variables: DB URL, Supabase service-role key (used only for
  account-deletion admin calls), SMTP password. The publishable anon key and project URL are public by design.
- Logs: JSON lines with request id, route, status, latency and user id. Never CV text, email bodies or
  addresses.
- Dependencies pinned. `pip-audit` and `npm audit --omit=dev` run in CI and are reported, not blocking.

## 7. Repo and runtime changes

- `backend/app/db.py` → psycopg 3 pool. `transaction(conn, user)` sets `ROLE authenticated` and the JWT claims
  locally.
- `backend/migrations/001_init.sql`, `002_rls.sql`, plus `app/migrate.py` (runs at startup under an advisory
  lock and records applied files in `schema_migrations`).
- Placeholders `?` → `%s`. `BEGIN IMMEDIATE` → plain transactions. SQLite-specific upserts reviewed one by one.
- `backend/Dockerfile` (slim Python, non-root user, `uvicorn --proxy-headers`, healthcheck).
- `docker-compose.yml`: `db` (postgres:17 with a `auth.users` stub and `auth.uid()` for local RLS), `api`
  (`AUTH_MODE=dev`), `web` (Vite). This is the "run it from GitHub with no accounts" path.
- Frontend: `@supabase/supabase-js` for auth only, react-router with real paths (`/`, `/start`, `/app/...`),
  `api.ts` attaches the bearer token, a "server waking up" state, and a demo banner.
- `.github/workflows/ci.yml` (ruff, pytest against a Postgres service, tsc, oxlint, vite build),
  `keepalive.yml` (daily `/readyz`), `cleanup.yml` (weekly demo-user cleanup through an authenticated admin
  endpoint).
- Docs: README (hosted link, local `docker compose up`, env vars), `docs/DEPLOY.md` (exact setup and rollback),
  `docs/PRIVACY.md`.

## 8. Testing (added to v2 §15)

| Layer | What |
|---|---|
| Isolation | Two users. For every personal endpoint, B gets 404/empty for A's ids. Direct SQL as `authenticated` with B's claims returns 0 of A's rows |
| Auth | missing / expired / wrong-audience / bad-signature token → 401. Anonymous user can't use smtp. `AUTH_MODE=dev` with `ENV=production` refuses to start |
| Sending | recipient = verified email from the token. Unverified email → capture only. Daily cap → 429 and no delivery row marked sent |
| Migrations | empty DB → all migrations → seed → idempotent second run |
| Retention | demo user older than 7 days is deleted with all rows. Account deletion cascades |
| Smoke (deployed) | script hits the public URL: landing 200, `/readyz` 200, demo sign-in → profile → rank → draft → capture |
| Existing | all 44 v2 tests ported to Postgres, plus persona evaluation |

## 9. Order of work (risk first)

| When | Step | Done when |
|---|---|---|
| Sat night | 1. Postgres port: pool, migrations, multi-user schema, RLS, docker compose. Port all tests | 44 tests + isolation tests green on Postgres |
| Sat night | 2. AI provider layer + grounded LLM email generation with validator and template fallback (local model on the GPU) | Validator tests green; 30 generated emails checked by hand (E7) |
| Sun AM | 3. Embeddings + semantic-fit signal + hybrid ranking; LLM CV extraction merged with the rule extractor | Ranking ablation and extraction precision/recall in EXPERIMENTS (E8, E9) |
| Sun AM | 4. Auth: backend JWT dependency + frontend supabase-js, Google + anonymous + linking | Sign-in works against the real Supabase project |
| Sun PM | 5. Sending rules + quotas, privacy page (incl. which AI provider sees CV text), delete account, demo cleanup | Tests green; real test mail reaches the signed-in user's inbox |
| Sun PM | 6. Deploy: Supabase migrations, API container, static app, hosted inference provider, CI, keep-alive | Public URL passes the smoke script, AI path included |
| Sun night | 7. AI-assisted founder enrichment (offline, reviewed) to grow the dataset 10 → 25. Hardening and full hosted click-through | `pipeline.build` validates; no console errors; isolation verified with two accounts |
| Mon AM | 8. README, DEPLOY, METHODOLOGY (9 headings), WALKTHROUGH, screenshots. Fresh-clone `docker compose up` test | Every brief line checked |
| Mon ≤ 4 PM | 9. **You:** demo video, Google Doc, Tally submission. Repo visibility or reviewer access | Links open logged-out |

**Cut order if time runs short:** Turnstile → AI ranking of angles (keep exact + semantic angles, ordered by
strength) → anonymous-to-Google linking → weekly cleanup job (run by hand) → dataset beyond 25.
**Never cut:** grounded LLM emails with validator + fallback, the semantic-fit signal, isolation + RLS, token
verification, test-only sending, the ranked list, the public URL, the docs.

## 10. What you need to set up (I can't create accounts)

1. **Supabase project**, region Mumbai (`ap-south-1`). Send me the project URL and the publishable/anon key.
   Put the DB connection string and the service-role key into the API host's environment variables only.
2. **Google Cloud OAuth client** (Web application). Consent screen: External, scopes `openid email profile`
   only. Authorized redirect URI: `https://<project-ref>.supabase.co/auth/v1/callback`. Put the client ID and
   secret into Supabase → Auth → Providers → Google.
3. In Supabase Auth: turn on **anonymous sign-ins** and **manual identity linking**. Set the Site URL and
   redirect URLs to the static app's domain and `http://localhost:5173`.
4. **API host account** (Render or Koyeb, after we check pricing), connected to the GitHub repo.
5. **Static host account** (Cloudflare Pages, Vercel or Netlify), connected to the repo.
6. **SMTP mailbox** for real test sends: a Gmail app password on a project address works.
6b. **Hosted inference account** for the deployed app (§12.2): Cloudflare (Workers AI) and/or Groq. The token
   goes only into the API host's environment variables. Reviewers need nothing.
6c. **Local model runtime** for development and offline enrichment: OK to install Ollama (about a 1 GB installer
   plus a ~5 GB model download) on this laptop? It isn't installed yet.
7. Decide **repo visibility**: public, or add Proofr's reviewer. The committed data is derived facts with source
   links; raw third-party datasets stay out of git.

## 12. AI layer

### 12.1 What uses a model, and what doesn't
| Model does | Code does |
|---|---|
| Read a CV into structured education, experience, projects (with a one-line summary), skills, interests, goals | PDF checks, page/size limits, verifying every AI fact against the CV text |
| Propose founder/company facts from cached official pages (offline, reviewed before commit) | Fetching (robots, SSRF guard), provenance, validation of curated JSON |
| Embed user evidence and company/founder evidence; similarity finds related work without shared keywords | Exact ties: same institution (aliases), same employer, sector, stage, hiring |
| Choose and phrase the 2–4 strongest reasons to reach out, from candidate evidence pairs only | Building the candidate pairs, scoring, ranking aggregation, the career-fit floor |
| Write the email from a fact packet, citing fact ids per sentence | Checking every citation, blocking unsupported claims, word limit, fallback |
| — | Auth, isolation, recipient safety, quotas, outreach state |

### 12.2 Where the models run (a hosted backend can't reach Ollama on a laptop)
One provider interface, `chat(messages, schema) -> json` and `embed(texts) -> vectors`, with three
implementations chosen by environment:
| Provider | Used for | Notes |
|---|---|---|
| `ollama` (local, RTX 3050 6 GB) | Development, docker compose, offline founder enrichment, evaluations | 7B instruct at 4-bit fits 6 GB; 3B as the fast option. Not installed yet |
| Hosted free tier, open-weight models | The deployed app | Candidates: **Cloudflare Workers AI** (10,000 Neurons/day free, resets 00:00 UTC; some heavy models return 403 on the free plan since Jul 2026) and **Groq** (free tier, per-model limits, no card). Pick after measuring which allowed models pass our evaluation and how many requests a day the allowance really covers |
| `template` | Whenever a provider is unavailable, over quota, or fails validation twice | Today's deterministic composer and rule extractor. Clearly labelled in the UI |

**Embeddings:** `bge-small-en-v1.5` (384 dims, MIT licence) as the default, `all-MiniLM-L6-v2` as the
comparison. The founder/company side (a few hundred texts) is precomputed offline and stored in Postgres as
`real[]`. Similarity is NumPy cosine in the API; no vector database at this size. The user side is embedded at
request time by the same model through the hosted provider. **Check:** vectors for the same text from the local
and hosted runtimes must agree (cosine ≥ 0.99 on a sample); if not, the corpus is embedded through the hosted
endpoint too. Supabase Edge Functions also offer built-in `gte-small` embeddings with no external API, as a
fallback option.

**Budget guards:** per-user AI call caps (e.g. 30 generations/day), caching by content hash (same CV → same
extraction; same packet + angle + variant → same email), and a global daily ceiling under the free allowance.
Over the ceiling → template path with a visible notice, never an error page.

**Privacy:** CV text goes to the chosen hosted provider for extraction. The upload screen and privacy page say
so. Self-hosters can keep everything local with `ollama`.

### 12.3 CV understanding
- The LLM returns JSON for a fixed schema. Each item must carry a **verbatim excerpt**.
- Validation drops any item whose excerpt isn't in the CV text (whitespace-normalised), or whose value isn't
  supported by its excerpt (alias-normalised for institutions and employers).
- The result is merged with the rule extractor (union, de-duplicated, `origin = ai | rules`). The user still
  confirms every fact.
- **Eval (E9):** precision/recall per field for rules vs AI vs merged, on the 6 fixtures plus 4 new synthetic CVs
  with harder layouts (no headings, mixed sections, a career-switcher, a research CV). The student fixture must
  still yield no invented employer.

### 12.4 Semantic matching and hybrid ranking
- Evidence items: user projects (name + summary), skill groups, goals; company product, domain tags,
  talking points; founder background/interests.
- New career signal **semantic fit** replaces the keyword-taxonomy "domain" signal (keyword taxonomy stays as
  the fallback). It takes the best user↔company pair, maps cosine to points with thresholds calibrated on the
  personas, and is shown as *"Your PaperPal (RAG chatbot over papers) ↔ their enterprise knowledge assistant"*,
  not as a bare number.
- Exact ties stay exact: shared institution and employer are facts, not similarities.
- **Eval (E8):** precision@5/@10 per persona for v2 rules vs hybrid, with the hand labels unchanged. Add 2
  personas whose fit is only semantic (e.g. "document search with vector DBs" vs "knowledge assistant") to show
  what keyword matching misses.

### 12.5 Outreach reasoning (angles)
- Code builds candidate pairs (exact ties + semantic pairs over threshold), each with evidence ids on both
  sides.
- The LLM ranks them and writes a one-line rationale for the top 2–4. It may only reference candidate ids;
  anything else is discarded.
- Zero candidates → the labelled company-interest angle, as in v2.

### 12.6 Grounded email generation
- Input: a fact packet (confirmed user facts, sourced founder/company facts, chosen angle, target role, tone),
  each fact with an id.
- Output JSON: `{subject, sentences: [{text, fact_ids}]}`.
- Validator:
  1. every cited id exists in the packet;
  2. every sentence except greeting, ask and sign-off cites at least one fact;
  3. names, organisations and numbers in a sentence appear in its cited facts (or are the user's or founder's
     name or the company);
  4. claim blocklist ("I've used your product", "for years", "I've been following", unsupported experience
     claims);
  5. ≤ 120 words.
- On failure: one retry with the validator's errors fed back, then the template. Flagged sentences are shown,
  never silently kept. "Facts used" is built from the cited ids, so provenance survives.
- "Regenerate" changes wording or tone with the same facts. Edited drafts are never overwritten without
  confirmation (unchanged).
- **Eval (E7):** validator pass rate, retries, fallback rate, unsupported claims found by hand in 30 emails,
  latency p50/p95, tokens/Neurons per email. Template vs LLM side by side for the same 5 founders.

### 12.7 Not doing (and why)
- **Gmail OAuth sending:** a sensitive scope and Google's unverified-app warning. SMTP to the user's verified
  address covers the test send.
- **Agents or a vector database:** nothing here needs either at a few hundred founders.
- **Fine-tuning:** no labelled data to justify it.

## 13. Unchanged from v2

Curated, sourced dataset and its validation. Career-fit / shared-background scoring, unknown ≠ mismatch, the
career-fit floor, persona evaluation. Angles and the fact-grounded composer with "Facts used". Never overwriting
edits. Outreach state machine (labelled simulated). Email discovery stays **on hold** until you share your plan.

# Overlap: plan v3 (production)

v2 (`docs/PLAN.md`) built a working single-user local app. v3 makes it a hosted, multi-user product that is safe
to put on the internet. **v3 overrides v2 on deployment, auth, data layer and sending.** Matching, angles, the
composer, the curated dataset and the "never email a founder" rule are unchanged.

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
| Sat night | 2. Dataset 10 → 25 (B2B SaaS-heavy), in parallel | `pipeline.build` validates; coverage in EXPERIMENTS |
| Sun AM | 3. Auth: backend JWT dependency + frontend supabase-js, Google + anonymous + linking | Sign-in works against the real Supabase project |
| Sun PM | 4. Sending rules + quotas. Privacy page, delete account, demo cleanup | Tests green; real test mail reaches the signed-in user's inbox |
| Sun PM | 5. Deploy: Supabase migrations, API container, static app, CI, keep-alive | Public URL passes the smoke script |
| Sun night | 6. Hardening: headers, rate limits, logs, cold-start UX. Full click-through on the hosted URL | No console errors; isolation verified on prod with two accounts |
| Mon AM | 7. README, DEPLOY, METHODOLOGY (9 headings), WALKTHROUGH, screenshots. Fresh-clone `docker compose up` test | Every brief line checked |
| Mon ≤ 4 PM | 8. **You:** demo video, Google Doc, Tally submission. Repo visibility or reviewer access | Links open logged-out |

**Cut order if time runs short:** Turnstile → anonymous-to-Google linking (demo stays separate) → weekly cleanup
job (run it by hand) → rate limits beyond sends → dataset beyond 25.
**Never cut:** isolation + RLS, token verification, test-only sending, the ranked list, the public URL, the docs.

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
7. Decide **repo visibility**: public, or add Proofr's reviewer. The committed data is derived facts with source
   links; raw third-party datasets stay out of git.

## 11. Unchanged from v2

Curated, sourced dataset and its validation. Career-fit / shared-background scoring, unknown ≠ mismatch, the
career-fit floor, persona evaluation. Angles and the fact-grounded composer with "Facts used". Never overwriting
edits. Outreach state machine (labelled simulated). Email discovery stays **on hold** until you share your plan.

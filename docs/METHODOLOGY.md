# Overlap: methodology

*Find the right founders. Start conversations worth having.*

Overlap helps a student or early-career engineer reach founders of Indian startups. It reads their CV, ranks
founders by how well the company fits their goals and by what they genuinely share, shows a sourced dossier,
drafts a short email from checked facts, lets them edit it and send a **test to their own inbox**, and tracks the
conversation. This document covers the state as of 5 December 2026. Every number below comes from a real run in
the repo; things not yet measured are marked as such.

---

## 1. Approach

**The problem I'm solving.** Cold emails fail for two reasons: they go to the wrong person, and they say nothing
specific. A tool that sends more generic emails faster makes both worse. So Overlap optimises for *one good
email to the right founder*, not volume.

**Principles I held to throughout:**
1. **Evidence over fluency.** Every fact about a founder links to the page it came from, with the date we
   retrieved it. Every sentence in a generated email cites the facts behind it. If we don't know something, the
   app says "unknown" instead of guessing, and an unknown never counts as a mismatch.
2. **Angle first, then email.** Before any text exists, the app shows *why* this founder: "you both studied at
   IIT Madras", "they work on observability and you built an OpenTelemetry project". The email is built from
   that angle. If there is no genuine overlap, it says so and offers a clearly labelled company-interest email
   instead of inventing common ground.
3. **Two scores, kept apart.** A shared college doesn't make someone the right person to ask for a job, and a
   student with no work history shouldn't be ranked as a bad match. Career fit and shared background are
   scored separately and the user chooses how much each counts.
4. **Safe by construction.** The recipient of every send is fixed on the server, so no request can reach a real
   founder. Test sends go only to the user's own inbox and never change outreach status.
5. **Measure, then decide.** Each data source, ranking choice and email method was tested on real data before I
   committed to it (experiment log in `docs/EXPERIMENTS.md`).

**How I worked.** I studied the reference product (mpped.com) for the flow, then built a thin vertical slice on
real data first (10 hand-curated startups, CV → ranking → email → test send → tracking) before widening anything.
Each step was tested and committed separately.

---

## 2. Data sourcing

**Goal:** Indian startups in AI, developer tools, B2B SaaS and fintech, with founders and enough sourced
background to personalise an email.

**What I tried and what the measurements said:**

| Source | Result | Decision |
|---|---|---|
| Wikidata (CC0) | 425 Indian companies with a "founded by" statement, mostly film studios, NGOs and parties; narrowing to notable, active ones left 168, only ~20 of them tech startups. Razorpay, CRED, Swiggy and Zepto have no founder link | Secondary enrichment only |
| Company websites | 6 of 10 seed startups name their founders on their own pages; some publish rich bios | Best for verification and product, careers and engineering facts; too slow for discovery |
| Wikipedia API | HTTP 403 without personal contact details in the User-Agent, which I won't add | Dropped |
| Startup Portfolios API (12 accelerator portfolios) | 323 target-sector Indian companies still active; 83% have a website, 68% name founders, 49% of founders have a bio | Founder names, roles and bios |
| YC companies dataset | 116 active target-sector Indian companies, founder titles and bios | Founder roles and bios |
| Arthaive funding records | 14,739 Indian deals, 480 target-sector companies with a round since 2024, each linked to its news article | Stage, recency and the round's source link |
| Startup India 2026 | 31,867 registered startups, no founders, 42% have a website | Not used: no founder data |
| Koushith/YC-startups, RummageLabs | Contact emails: 28 of 208 Indian companies have one, mostly role inboxes; RummageLabs has no Indian companies | Used only to drop acquired or inactive companies |

**How the database is built (90 companies, 204 founders, 847 facts):**
- **10 hand-curated companies.** I read each company's own site, careers page, engineering blog and funding
  coverage and wrote short *derived* facts ("IIT Bombay", "ex-Atlassian", "hiring backend engineers"), each
  pointing at its source. No copied bio text.
- **80 imported companies.** An importer merges the accelerator, YC and Arthaive records by normalised company
  name, drops acquired or inactive companies, and turns bios into derived facts (college, past employer) with
  conservative rules. I checked every extracted employer and college by hand and tightened the rules until no
  junk was left (for example, job titles and universities being read as employers). Hand-curated companies win
  on any clash.
- **Provenance model:** each fact can have several sources (`fact_sources`), and "when we retrieved it" is kept
  separate from "when the source says it was written".

**Coverage, measured:** stage known for 85 of 90 companies, a hiring signal for 30; 66 of 204 founders have a
known college, 38 a known past employer. 91 of 204 founders meet my *minimum useful profile* (sourced identity
and role, company product and sector, plus a background fact or a company talking point). This is the honest
limit of free data: founder backgrounds are sparse, which is why matching treats missing data as unknown.

---

## 3. Email-finding method

Finding an address, finding evidence for it and verifying that a mailbox exists are three different things. A
single "verified" badge would blur them, so Overlap keeps them apart and labels each founder with the strongest
evidence it actually has.

**Pipeline (offline, `python -m pipeline.emails`):**
1. **Official pages only.** Up to 14 pages per company on its own domain: home, about, team, contact, careers,
   privacy policy, `security.txt`, plus matching links from the home page. robots.txt is honoured, one request
   per second per host, and the fetcher refuses non-public addresses.
2. **Extract addresses** from text, `mailto:` links, Cloudflare-obfuscated addresses and "name [at] domain"
   forms; keep only addresses on the company's own domain.
3. **Match to founders** by naming convention (`first@`, `first.last@`, `flast@`, …). A founder's own published
   address also reveals the convention for their co-founders.
4. **DNS:** an MX lookup per domain (does it receive mail, and which provider hosts it).
5. **Label honestly:**

| Label | What it proves | What it doesn't |
|---|---|---|
| Published | The founder's own address is on an official page (linked, dated) | That they still read it |
| Pattern supported | A co-founder's published address shows the convention | That this mailbox exists |
| Domain OK, mailbox unknown | The domain receives mail | Anything about this address |
| No mail routing / Unknown | No MX records / DNS failed | Where they get email |

**Result on the real sample** (cold run, every page fetched live: all 90 companies, all 204 founders; full
report in `docs/EMAIL_REPORT.md`):
- 454 pages read, 620 skipped (14 by robots.txt; the rest 404s, off-site redirects or errors). 139 on-domain
  addresses found, 97 of them role inboxes (hello@, careers@, privacy@).
- **5 founders published (2%)** and **3 pattern supported (1%)**.
  - SigNoz (2): on the about page, and one founder is named as Privacy Officer in the privacy policy, a useful
    Indian-specific source.
  - Cardboard, Kailash Labs and Retape (1 each, plus 3 co-founders by pattern): a first-name address used as
    the company's contact (site footer, "write to …", security.txt). I checked each page by hand: the first
    name matches a founder and nobody else on the known team, but the founder's full name isn't next to the
    address, so identity is likely, not proven. A stricter rule (name beside the address) would move these
    three to "pattern supported".
- **194 founders domain-OK only (95%)**; 2 have no mail routing. 89 of 90 domains receive mail: Google
  Workspace 79, Microsoft 365 4, Zoho 2, other 4.

**What I deliberately didn't do:**
- **SMTP mailbox probing.** Many servers accept every address or rate-limit probes, home connections usually
  block port 25, and probing real people's mailboxes is a grey area. Mailbox status stays "not checked".
- **Scraping sites whose terms forbid it.**
- **Emailing anyone.**

Individual addresses stay in the local database; the repo and the UI show redacted forms (`p•••@signoz.io`).

**Honest takeaway.** Founders of these companies rarely publish a personal address (2–4% here; 9% on the first
10-company sample, which happened to include SigNoz). A source-based
method gives high-confidence results for a few founders and an honest "domain only" for the rest. That residual
is where a commercial finder earns its money (see Costs). A 30-founder comparison against Hunter's free tier
(E10) is the next experiment; it isn't run yet.

---

## 4. Matching and personalisation

**Reading the CV.** Uploads can be PDF, Word or plain text, or pasted. A rule-based reader goes first because
every fact must point at a line the user can see. It handles the layouts real CVs use:
- decorated, numbered, letter-spaced and inline headings;
- ignored sections such as certifications;
- role and company in either order, LinkedIn-style blocks and varied date formats.

I wrote six deliberately awkward CVs as tests; the first version of the reader failed all six, and the current
one passes them. A language model then reads the CV as a second pass, but a fact is only kept if the model
quotes a line that is really in the CV and that line contains the value, so it can't add an employer the CV
doesn't name. The user confirms every fact before it's used.

**Ranking.** Two scores from 0 to 100:

| Career fit | Points | | Shared background | Points |
|---|---|---|---|---|
| Skills/projects ↔ documented stack | 30 | | Same institution (aliases: "IIT-B" = "IIT Bombay") | 50 |
| Skills/projects ↔ product domain | 20 | | Same past employer | 40 |
| Target sector | 25 | | Shared interest or community | 20 |
| Hiring signal | 15 | | Same city (founder's own, never HQ) | 10 |
| Preferred stage | 10 | | (capped at 100) | |

- **Rank** = α · career fit + (1 − α) · shared background, with α = 0.6 by default and a slider for the user.
- **Floor:** founders with career fit under 20 are ranked after the rest.
- **No double counting:** one user fact supports only one career signal.
- **Unknown ≠ mismatch:** each signal is match, no match or unknown, and the UI shows how many signals were
  actually known.

**Is the ranking any good?** I wrote three invented personas and labelled which companies were relevant for each
*before* running the ranking. On the original 10 companies, precision@5 was 1.00, 1.00 and 0.80, and
precision@10 was 1.00, 1.00 and 0.70. The student with no work history still got career-fit matches.

On the full 90-company set P@5 is 0.80 / 0.60 / 0.40 (student / backend / generalist). Those numbers undercount:
the labels only cover the original 10 companies, so every imported company counts as irrelevant. The
"irrelevant" founders in the top 5 are Lab0 (the student's IIT Madras link), Coulomb AI (observability, the
backend engineer's field) and GroMo, FrontPage and AlgoTest (IIT Delhi founders of fintech companies, for the
generalist). I'd call all of them reasonable, but I didn't add them to the labels: labelling after seeing the
ranking would make the score meaningless. Labelling the other 80 companies blind is the next step.

One change came out of this evaluation. A generic match between a "FastAPI" skill and a company tagged "APIs"
was outranking founders who shared the student's college. "APIs" no longer counts as a technical stack topic,
so the student's top 5 now leads with shared IIT Madras ties (P@5 on the full set went 1.00 → 0.80 because an
unlabelled IIT Madras founder took the slot). The labels and weights were written by the same person, so this
shows the ranking behaves sensibly; it doesn't prove the weights are optimal.

**Writing the email.**
- **Inputs:** the model gets a numbered packet of confirmed user facts and sourced founder and company facts,
  plus the chosen angle.
- **Output:** JSON in which every sentence lists the fact ids it relies on.
- **A checker then rejects:**
  - citations of facts that don't exist, and content sentences with no citation;
  - names or numbers that aren't in the cited facts;
  - borrowed experience, e.g. "I've built enterprise knowledge assistants" when the user built a RAG chatbot
    and it's the *company* that builds assistants;
  - claims to have used the product or followed the founder;
  - invented durations, superlatives and links;
  - a misleading subject, or more than 120 words.
- **Injection:** fact text that looks like an instruction to the model is never shown to it.
- **On failure:** the model gets one retry with the checker's errors, then the deterministic template takes over.
- **Labels:** every draft says whether it was written by AI, by the template (and why) or edited by the user.

The checker reduces the risk of invented claims; it can't prove every sentence true, which is why the user
reviews every email before sending. The checker and generator have their own tests, including adversarial claim cases. On the real model (E7: 30
emails per model, every passed email read by hand), GPT-OSS 20B wrote 22/30 emails that passed the checker and
3 of those 22 still had an unsupported claim; 120B wrote 25/30 with 4 unsupported. I kept 20B as the default:
same error rate, half the p95 latency (11.4 s vs 22.3 s). Failed drafts fall back to the template, which is
accurate by construction.

---

## 5. Tools and AI used

| Purpose | Tool | Why |
|---|---|---|
| Email writing, CV second pass | Open-weight **GPT-OSS 20B** via Groq's free tier (120B to be compared); Ollama supported for fully local runs | Open-weight, strict JSON-schema output, no paid API; the same client works hosted and local |
| Fallback | Deterministic template composer | The app works fully with no model, no key and no network |
| PDF / Word reading | pypdf; `.docx` read with the standard library | Small, no native dependencies |
| DNS | dnspython | Standard, reliable MX lookups |
| Planned: semantic matching | bge-small embeddings (Cloudflare Workers AI free tier) + NumPy cosine | Hundreds of vectors don't need a vector database |
| Building it | Claude Code as a coding assistant | I designed, directed, reviewed and tested the work; the experiments, numbers and decisions here come from real runs |

**What I chose not to use:** agent frameworks, a vector database, fine-tuning, paid APIs and Gmail OAuth (its
send scope is sensitive and triggers an unverified-app warning). Nothing in the problem needs them, and each adds
cost or risk.

---

## 6. Tech stack and architecture

```
React + TypeScript (Vite)  ──/api──▶  FastAPI (Python 3.11)
  landing · get started             profile (CV → facts) · people (ranking, dossier)
  background · discover             drafts (angles, AI email + checker, template) · test send
  messages · outreach · data        outreach (state machine, timeline) · data (coverage)
                                          │
                     SQLite today, Postgres (Supabase) for hosting
                     companies · people · facts · fact_sources · sources
                     profile · drafts · deliveries · outreach · events · ai_calls · email evidence

Offline pipeline: import datasets → curate → validate → seed · fetch official pages · email discovery → report
```

- **Data integrity:** foreign keys, unique constraints and explicit transactions; seeding is idempotent.
- **Sending:** idempotency keys reserved before sending; an ambiguous SMTP failure is recorded as unknown and
  never retried automatically.
- **Fetching:** the fetcher re-checks every redirect, refuses private addresses, caps response size, honours
  robots.txt and caches pages on disk.
- **AI usage log:** `ai_calls` records only the model, outcome, latency and tokens; never prompt or output text.
- **Tests:** 144 automated tests covering the pipeline, CV reading, matching, AI email checks, the AI CV pass,
  email discovery and the API (including "a client-supplied recipient is ignored").
- **Hosted mode (built, not deployed):** Supabase Postgres with row-level security and Google sign-in plus anonymous demo
  sessions; a static frontend host and a container for the API; an HTTPS email API, because Render's free tier
  blocks outbound SMTP ports 25, 465 and 587 (per Render's docs); GitHub Actions for CI. The working local version is tagged so it stays runnable
  throughout the migration.

---

## 7. Costs

**What it costs to run today: ₹0.** Free datasets, free inference tiers, local SQLite, no paid service.

**Founder email discovery, per 1,000 founders** (from the cold run: 1,579 HTTP requests, 90 DNS lookups and
1,370 s for 204 founders at 90 companies):

| Per 1,000 … | Requests | Machine time | Money |
|---|---|---|---|
| founders processed | ~7,700 | ~1.9 h (mostly the polite one-request-per-second wait; parallel across companies) | ₹0 |
| founders with ≥ pattern-supported evidence | ~197,000 (only 8 of 204 qualified) | — | ₹0 |

The second row is the honest one: a cheap per-founder cost hides a low yield. **Not yet measured:** human review
time per founder, which is the real cost of this method and must be timed before quoting a labour figure.

**Commercial comparison** (official pricing pages, checked 5 Dec 2026, before tax):

| Provider | Published price | Notes |
|---|---|---|
| Hunter | Free: 50 credits/month. Starter: $34/month billed yearly ($408/year, 24,000 credits) or $49 monthly | 1 credit per email *found* (verification included); failed searches are free; verifying costs 0.5 |
| Snov.io | Trial: 50 credits. Starter: $39 for 1,000 credits | 1 credit per email search or verification |
| ZeroBounce | 100 free validations/month with a business-domain signup; pay-as-you-go from $39 for 2,000 | Verification only, not finding |

**Hybrid model.** Run the free source-based method first, then send only unresolved founders to a paid finder.
- At this sample's yield, about 960 of every 1,000 founders would go to the finder.
- On Hunter Starter billed yearly (about $0.017 per credit), that costs at most about **$16.30** in credits per
  1,000 founders, since you pay only when an address is found.
- That assumes the $408/year subscription is already paid; the free tier covers only 50 lookups a month.
- How many of those 960 Hunter actually resolves is unknown until the E10 comparison runs.

**AI inference.** Groq's free tier (no card). Measured in E7: about 2,200 tokens and a p50 of 2.1 s per email
with GPT-OSS 20B, including retries, so 1,000 emails use about 2.2 million tokens. The free tier's limit of
8,000 tokens a minute (hit in E7) allows about three emails a minute; I haven't priced the paid tier. Per-user and global daily caps keep a public demo inside the free allowance, and
the app falls back to the template, with a visible notice, when the cap is reached.

---

## 8. Limitations and trade-offs

- **Data depth vs breadth.** 10 companies are hand-curated and deep; 80 are imported and shallower. Only about
  45% of founders meet the minimum useful profile. I chose sourced and sparse over complete and invented.
- **Imported bios are third-hand.** Facts derived from accelerator and YC bios link to the directory page, not
  the founder's own page. They're good enough for an angle, but the user should check before relying on them.
- **Email discovery yield is low** (8 of 204 founders above "domain OK") and mailbox existence is never verified,
  because I chose not to probe real mail servers. The labels say exactly what's known.
- **Rule-based CV reading** works on the layouts I tested but will miss some, especially two-column PDFs whose
  text comes out interleaved; scanned PDFs can't be read at all, and the app asks the user to paste text. The
  model pass helps here, but only with facts it can quote.
- **The email checker reduces hallucination risk; it doesn't eliminate it.** It catches the claim patterns I've
  seen and tested, not every possible one. Human review is part of the design, not an afterthought.
- **Ranking weights are reasoned, not learned.** There is no outcome data (replies) to learn from, and the
  persona labels were written by the same person who set the weights.
- **Outreach tracking is simulated:** statuses are set by the user, since no real email is sent.
- **Submitted as a local app.** The multi-user mode (Supabase Postgres with row-level security, Google sign-in,
  anonymous demo sessions) is built and was tested by hand with two accounts, but isn't deployed; the brief
  allows GitHub plus setup steps, and running locally needs no account or key.

---

## 9. Beyond the product

- **Feedback should drive the weights.** Once real users mark replies, the ranking weights and the angle
  ordering can be fitted to what actually gets answered, per segment (students vs experienced engineers).
- **Evidence-tiered contact graph.** Store every contact observation with its source and date, re-check on a
  schedule, and let addresses age out. An address seen on an official page last week is worth more than a
  pattern guess, and the system should know the difference.
- **Warm paths before cold email.** Shared institution and employer data can surface people who could introduce
  the user, which usually beats a cold email.
- **Founder-side consent.** Let founders claim their profile and choose how they want to be contacted. That turns
  a scraping problem into a marketplace and removes the email-finding problem entirely.
- **Respect the reader's inbox.** Caps per founder across all users, so a popular founder doesn't get fifty
  near-identical emails from the same tool.

# Overlap: plan v2

*Find the right founders. Start conversations worth having.*

Proofr take-home: a cold-emailing tool for Indian startups, with mpped.com as the reference.
Deadline **Mon 7 Dec 2026, 6 PM IST**. Internal target **Mon 4 PM**. Submit at https://tally.so/r/KplXXz

v2 folds in (a) the Mapped study ([`docs/MAPPED_NOTES.md`](docs/MAPPED_NOTES.md)) and (b) the external plan review.
Section 14 lists every review point and what I did with it, including where I disagreed.

---

## 0. What we are optimising for

Proofr is hiring a founding engineer, not buying a cold-email app ("we will not use your product").
The assignment tests whether someone can take a minimal brief, make defensible decisions with unreliable data,
and ship something that works end to end. So we optimise for:

1. **The whole flow works on real data**: CV → ranked founders → profile → evidence-backed email → safe test send → tracking.
2. **Credible data and an honest founder-email method**, shown with **measured results on a real sample**.
3. **Every decision can be defended in a walkthrough**: small, readable codebase; no feature you can't explain.
4. **₹0 to run, no API keys**; AI only where it earns its place, with a deterministic fallback.

Not optimising for: feature count, database size, visual flourish, infrastructure.

---

## 1. The brief, decomposed

### 1.1 Functional requirements (mandatory)
| # | From the brief | Our interpretation |
|---|---|---|
| F1 | User uploads a CV *or* adds a profile + a few answers | PDF/TXT upload, or a manual form; 3 short questions |
| F2 | Extract education, past companies, skills, interests | Each fact shown with the CV excerpt it came from; user confirms/edits |
| F3 | Ranked people with role, company, **reason relevant** | Two scores (career fit, shared background), evidence-backed reasons |
| F4 | Profile view: experience and background | Dossier: background, experience, education, company, sources; missing data shown as unknown |
| F5 | Short personalised email from what user and person have in common | Outreach **angle** first, then a fact-grounded draft with a "facts used" panel |
| F6 | User reviews, edits, sends | Editor; send = test delivery only |
| F7 | Don't send to real people; test send to yourself | Server-side enforced; no bypass flag exists |
| F8 | Who was contacted and what happened next | Outreach pipeline with status transitions, notes, follow-up date, timeline |
| F9 | Own database of Indian startups you'd want to work at, sourced yourself | 30–50 curated startups, primary sources first, provenance + retrieval date on every fact |
| F10 | How to find + verify founder emails, cost per 1,000, working approach on a real sample | Evidence-tier discovery pipeline run on the sample; measured report; cost model with three denominators |

### 1.2 Constraints
No API keys · open-source models / free tools only · frugal · no keys in repo · respect every site's terms ·
don't email real founders · own work · don't copy any tool.

### 1.3 Deliverables
Tool (GitHub + clear setup; hosting optional) · repo with short README · **Methodology Google Doc** (9 headings,
fixed order) · Tally note on database + email approach · optional beyond-the-product · about you (yours).

### 1.4 Evaluation criteria → our evidence
| Criterion | Evidence we will hand them |
|---|---|
| Working tool end to end on a real sample | Demo video + README walkthrough + API flow test |
| Judgment (methodology doc) | Experiment log written as hypothesis → experiment → result → decision |
| Data + founder emails | Data page with coverage stats; email discovery report with measured counts |
| Engineering + frugality | Modular monolith, ~8 runtime deps, tests incl. failure modes, ₹0 run cost |
| Product thinking (brownie) | Career-fit vs connection split, outreach angles, north-star metric, roadmap |
| UI/UX (brownie) | Clean "Why this person?" experience; no gimmicks |

---

## 2. Open gaps and how they're handled

| # | Gap | Resolution | Who |
|---|---|---|---|
| G1 | Study Mapped | **Done**: notes in `docs/MAPPED_NOTES.md` | — |
| G2 | "Startups **you** want to work at" is your judgement | I propose criteria + a candidate list; **you approve/edit**; "why selected" per company | **you** (target roles/sectors) |
| G3 | Methodology must be a Google Doc | I write `docs/METHODOLOGY.md` with the exact headings; you paste into a Google Doc and set link sharing (your Docs connector is disconnected) | you |
| G4 | Real test send to own inbox | Works with zero credentials via the built-in capture outbox; a real send needs your Gmail app password in `.env` | you (5 min) |
| G5 | Local LLM | **Stretch only**, after the core works; needs your OK to install Ollama + a ~2 GB model | **you** |
| G6 | Mailbox-level SMTP checks | Deprioritised; at most a small opt-in sample if port 25 is reachable, never at scale | **you** |
| G7 | Hosting | **Not public** by default: it's single-user and holds CVs. GitHub + one-command setup + demo video. | — |
| G8 | Project folder | Move to `D:\Projects\Hack\overlap` before building | **you** |

---

## 3. Data: startup + founder database (F9)

### 3.1 What experiments already showed (real runs, 5 Dec)
- **Hypothesis:** Wikidata can be the startup source (open, CC0, structured).
- **Experiment 1:** `country = India ∧ founded by ∧ inception ≥ 2008` → **425 companies**, mostly film studios,
  NGOs, political parties, self-promotional entries.
- **Experiment 2:** + English Wikipedia article (notability) + HQ in India + not dissolved → **168 companies**,
  of which only **~20** are tech startups. Razorpay, CRED, Swiggy and Zepto have **no "founded by" statement**.
- **Decision:** Wikipedia/Wikidata are **enrichment, not foundation**. They also have a notability bias towards
  late-stage companies, while a job seeker often gets more from a 30-person startup whose founder still hires
  directly. Discovery becomes manual curation from primary sources.
- The SPARQL queries and counts go into `docs/EXPERIMENTS.md` and the methodology doc.

### 3.2 Target: **30–50 startups**, depth over breadth
Brief: "a working approach on a real sample matters more than a big database."
Mix of stages on purpose: ~⅓ early (seed–A), ~⅓ growth (B–C), ~⅓ late. A job seeker needs reachable founders,
not only famous ones.

**Selection criteria** (written into the doc, and each company carries its own `why_selected`):
HQ in India · product company, not services · still operating · has an official website with a founder/team page
· sector matches the target user's interests (you decide: G2) · bonus: public engineering blog, careers page with
engineering/intern roles.

### 3.3 Sources, in priority order (only where terms permit; manual curation where in doubt)
| Priority | Source | What we take | How |
|---|---|---|---|
| 1 | Official company site (about/team/careers) | product, founders + roles, HQ, careers/hiring signal | fetch ≤3 pages/site, robots.txt checked, polite UA, cached |
| 1 | Official founder bios (company site, founder's own site) | education, past employers, interests | same |
| 2 | Company engineering blog | documented stack, 1–2 talking points | same; time-boxed |
| 2 | Accelerator / VC portfolio pages | **discovery only** (which startups exist, stage) | read by a person, not scraped |
| 3 | Wikipedia (MediaWiki API) | founding year, founders, HQ for later-stage cos | official API, CC BY-SA, attributed |
| 3 | Wikidata (SPARQL) | founder education/employers, identifiers | official endpoint, CC0 |
| 4 | Public interviews / press | background facts | manual, cited |

Not used: LinkedIn, Crunchbase, Tracxn (terms forbid automated use / paid), any login-walled source.

### 3.4 Data model: every fact has a source
Facts are rows, not free text. Each fact links to a `source` (URL, kind, **retrieved_at**).
This drives the evidence panels, the coverage stats and matching. **Unknown is stored as absence, never guessed.**
Dropped from v1: birthplace (weak signal, needless personal data); "same city" from company HQ (HQ ≠ where the founder lives).

### 3.5 Pipeline (`backend/pipeline/`, offline, idempotent)
```
discover (manual list: data/seed.csv with why_selected)
  → fetch   official pages (robots.txt, https only, public IPs only, ≤3 redirects, 10 s timeout, cache to data/cache/)
  → extract candidate facts (rules: team/about sections, "ex-<Company>", "<Degree>, <Institution>", stack keywords)
  → enrich  Wikipedia/Wikidata where an entity exists
  → review  data/curated/<slug>.json: a person confirms/fixes facts; the reviewer's edits win
  → validate: every fact has a source + date; no duplicate people; founder role present; domain parses
  → snapshot data/startups.json (committed, with attribution) → seed SQLite (upsert by slug; re-runnable)
```
Honesty note for the doc: curation is **assisted**. Tools fetch and pre-extract; a person confirms. Coverage per
field is measured and reported, e.g. "founders with ≥1 sourced education fact: X/Y".

---

## 4. Founder email discovery (F10): evidence, not guesses

Three different problems, kept apart: **generating** a candidate address, **finding** public evidence for it, and
**verifying** that a mailbox exists. One misleading `verified` flag would mix them up, so we don't have one.

### 4.1 Pipeline (`backend/app/emails/`)
```
founder name + official domain
  → evidence: exact address published on an official page?            → PUBLISHED (link + date)
  → evidence: other addresses on the domain reveal the naming convention (e.g. first@) → PATTERN_SUPPORTED
  → otherwise generate candidates from common founder patterns          → PATTERN_GUESS (ranked by prior)
  → domain checks: syntax · domain resolves · MX present                → else NO_MAIL_ROUTING
  → optional, opt-in, small sample: SMTP RCPT (no message sent) + catch-all probe
        → MAILBOX_ACCEPTED (non-catch-all) · CATCH_ALL (unverifiable) · REJECTED · INCONCLUSIVE
```
**Evidence levels** shown in the UI as labels with an explanation (no percentages):
`Published` › `Mailbox accepted` › `Pattern supported` › `Domain OK, mailbox unknown` › `Unknown` /
`No mail routing`. Each label says what it proves *and* what it doesn't (e.g. "MX only means the domain receives
mail; this specific mailbox is unknown").

### 4.2 Real-sample report (`docs/EMAIL_REPORT.md`, generated by `scripts/email_report.py`)
Measured over all founders in the DB (target 30–80 founders): founders examined · exact published addresses
found · domains with MX · pattern-supported · guess-only · mailbox-level results (if run) · catch-all domains ·
inconclusive · wall-clock time and HTTP/DNS requests per founder.
**Privacy:** guessed or found individual addresses are **not committed**. They live in the local DB (gitignored).
The repo gets aggregates, redacted examples (`a•••@domain.in`) and the code to reproduce.

### 4.3 Cost per 1,000 founders: three denominators, measured inputs
Reported separately: per 1,000 **founders processed** · per 1,000 **candidate addresses** · per 1,000
**addresses at ≥ "pattern supported"** (and ≥ "mailbox accepted" if measured).
Inputs: measured requests and time per founder from the real run · infra (₹0 locally; a VPS that permits port 25
if mailbox checks are needed) · **manual review minutes per founder, timed on the real sample**, priced
separately as labour. Paid finder/verifier prices are quoted **only from their pricing pages, with date and
link**, as a comparison. Nothing is quoted from memory.

---

## 5. Matching: career fit and shared background, kept apart

A shared college doesn't make someone the right person to contact for a job, and a student with no work history
shouldn't lose 60% of the score by default. So there are two scores, each 0–100:

**Career fit**: is this founder's company relevant to what I want?
| Signal | Pts | Evidence required |
|---|---|---|
| Skills/projects ↔ **documented** stack | 30 | stack fact from careers page / eng blog |
| Skills/projects ↔ product domain | 20 | product fact (e.g. "RAG project" ↔ "document AI") via a small curated domain taxonomy |
| Target sector match | 25 | company sector fact |
| Target role ↔ hiring signal (careers page lists eng/intern roles) | 15 | careers fact |
| Stage preference (early/growth/late) | 10 | stage fact |

**Shared background**: do we genuinely have something in common?
| Signal | Pts | Evidence required |
|---|---|---|
| Same institution (alias-normalised: "IIT-B" = "IIT Bombay") | 50 | founder education fact |
| Same past employer | 40 | founder employer fact |
| Shared interest/community (sourced founder interest only) | 20 | founder interest fact |
| Same city (founder's own sourced location, never HQ) | 10 | founder location fact |
(capped at 100)

**Rank = α · career_fit + (1 − α) · shared_background**, with α = 0.6 by default and a slider in the UI
("Prioritise: career fit ↔ shared background"). Missing data counts as 0 but is **shown as unknown**, along with
the number of supporting sources, so a sparse profile isn't mistaken for a bad match.
No weak inferences: "AI company" doesn't imply Python, and HQ doesn't tell us where the founder lives.

**Is it any good?** Three synthetic personas (final-year SDE student with no work history, backend engineer with 2
past employers, product-minded generalist) are run against the real DB. Tests assert that their top-10s differ
meaningfully and that the student still gets career-fit matches. The doc reports the top-5 per persona with
reasons. Weights are a starting point, chosen by reasoning and checked on the personas, not tuned on outcomes.
The doc says so.

---

## 6. Personalisation: angle first, then a fact-grounded email

### 6.1 Outreach angles (the differentiator)
Before any email exists, the dossier and editor show **2–4 candidate angles**. Each one is a *supported statement
with evidence on both sides*:
- "Your retrieval-based project ↔ their document-AI product" (your CV excerpt · their product page)
- "You both studied at IIT Delhi" (your CV · founder bio link)
- "Their eng-blog post on Kafka migrations ↔ your event-pipeline internship" (blog link · your CV)
The user picks one (the strongest is the default). This makes the reasoning visible and lets the user reject a
connection that isn't really meaningful.

### 6.2 Deterministic composer (default and fallback)
A **fact packet** goes in: user facts (confirmed only), founder/company facts (sourced only), the chosen angle and
the user's target role. Every sentence is built from a fact:
subject (leads with the angle) → who I am (1 line) → angle sentence → why I fit (most relevant confirmed project/
skill) → specific ask (short call about intern/early-career eng roles) → sign-off. ≤120 words, varied phrasing
per slot for Regenerate, editable template. The **Facts used** panel maps each sentence to its sources.

### 6.3 Optional local LLM (stretch, after core)
Ollama (e.g. `qwen2.5:3b`) **rewrites wording only**, sentence by sentence. Validation:
1. Each output sentence must be supported by a fact in the packet (lexical/entity overlap above a threshold).
2. Reject claim patterns that are never supported by construction ("I've used your product", "for years",
   "I've been following", "passion for", experience claims without a matching fact).
3. Entities/numbers not in the packet → reject.
4. Any failure → keep the deterministic draft; offer the rewrite as a *suggestion* with unsupported sentences
   highlighted.
Honest framing in the doc: this **reduces** hallucination risk. It doesn't guarantee truth, so the human review
step stays mandatory.
The LLM can also do structured CV extraction (JSON), where every value must appear verbatim in the CV text.

---

## 7. Sending and tracking: safety by construction

### 7.1 Test-only delivery
- **No real-send flag exists.** The server **ignores any client-supplied recipient**. It delivers only to
  `TEST_INBOX` from config. The founder's address is kept as *intended-recipient metadata*.
- Transports: **`capture`** (default, zero credentials: the rendered message is stored and shown in a **Test
  outbox** view) and **`smtp`** (optional; your own inbox via app password from `.env`).
- The rendered message is headed `[TEST: intended for <Founder>, <Company>]`.
- **`.eml` / mailto exports** use the test inbox as `To:` too. The intended recipient only appears in the header
  note, so exports can't bypass the guard.
- **Idempotency:** each send carries a client key; a duplicate key returns the first result, and the button is
  disabled in flight. **SMTP failure** keeps the draft and records a failed delivery with the error.

### 7.2 Delivery events ≠ outreach status
Test deliveries never move a person to "contacted". Outreach status is a separate, explicit transition, labelled
**simulated** in this build:
`Not contacted → Drafted → Sent (simulated) → Replied (simulated) → Call booked → Closed` (+ `No reply`), with
allowed-transition rules, notes, follow-up date and a timeline of events (draft created/edited, test delivered,
status changed).

---

## 8. CV extraction: don't underestimate it

- pypdf → text. Limits: ≤5 MB, `%PDF` magic bytes, **≤6 pages**, ≤60k characters.
- **Near-empty text** (scanned PDF) → "We couldn't read text from this PDF (likely scanned). Enter your details
  manually." with the form pre-opened. **Malformed PDF** → a clear 400, never a 500.
- Section detection (Education / Experience / Projects / Skills / Interests + common synonyms) → rule extractors.
  **Projects are first-class**: students have projects, not employers.
- **Every fact carries its excerpt + section**. "What we understood" shows *"B.Tech CSE, IIT Delhi, 2022–26"*
  under the chip. The user confirms, edits or removes each one. **Reset profile** wipes the CV text, facts and
  drafts.
- Missing sections → the background questions cover them (interests, target roles/sectors, hometown).
- **Six synthetic fixture CVs** (generated by script, no real people): single-column · two-column · student with no
  work experience · experienced engineer (3 employers) · image-only/scanned · malformed file. Tests assert expected
  facts and that **no employer is invented** for the student.

---

## 9. Architecture

```
┌────────────────────── React + TS + Vite + Tailwind ─────────────────────┐
│  Background · Discover (table/dossier) · Messages · Outreach · Data     │
└──────────────────────────────┬───────────────────────────────────────────┘
                               │ REST /api (same origin in prod)
┌──────────────────────────────▼───────────────────────────────────────────┐
│ FastAPI modular monolith (Python 3.11), bound to 127.0.0.1 by default     │
│  profile/   cv parsing, fact extraction with excerpts, reset              │
│  matching/  career-fit + shared-background scores, reasons, angles        │
│  compose/   fact packet, deterministic composer, optional LLM + validator │
│  emails/    evidence-tier discovery, DNS checks (+opt-in SMTP probe)      │
│  outreach/  drafts, deliveries (capture/smtp, idempotent), status machine │
│  data/      companies, people, facts, sources, coverage stats             │
│  db.py      sqlite3, PRAGMA foreign_keys=ON, WAL, explicit transactions   │
└───────┬────────────────────────────────────────────────┬─────────────────┘
        │                                                │ optional
   overlap.db (SQLite, gitignored)                 Ollama @ localhost
        ▲
        │ seed (idempotent upsert)
 pipeline/ (offline): seed.csv → fetch → extract → enrich → curated/*.json → validate → startups.json
```

**Why this stack (walkthrough answers):**
- **SQLite over Postgres:** one user, a few thousand rows, zero ops, a file reviewers can open. Postgres becomes
  worth it with multi-user + concurrent writes (in the roadmap).
- **No ORM:** about 10 tables; plain parameterised SQL is easier to read and defend.
- **Rules + scoring over an LLM ranker:** deterministic, explainable, testable, free; an LLM adds cost and
  variance without evidence that it ranks better.
- **Modular monolith:** one process, clear module boundaries; nothing here needs separate services.
- **Runtime deps (pinned):** fastapi, uvicorn, python-multipart, pypdf, dnspython, httpx. Dev: pytest, ruff, fpdf2
  (fixture CVs). Frontend: react, react-router, tailwind. `package-lock.json` committed.

## 10. Data model (SQLite)
```
sources(id, url UNIQUE, kind, title, retrieved_at, license)
companies(id, slug UNIQUE, name, website, domain, why_selected, created_at)
people(id, slug UNIQUE, company_id FK, name, role)
facts(id, subject_type CHECK IN('company','person'), subject_id, kind, value, detail, source_id FK)
   kinds: product, sector, stage, team_size, hq, stack, careers, hiring, talking_point,
          education, employer, interest, location, bio
email_findings(id, person_id FK, address, method, evidence_level, evidence JSON, checked_at,
               UNIQUE(person_id, address))
domain_checks(domain PK, resolves, mx_hosts JSON, catch_all NULL, checked_at)
profile(id=1, name, email, cv_text, updated_at)                       -- single user, local
profile_facts(id, kind, value, excerpt, section, origin CHECK IN('cv','answer','manual'), confirmed)
drafts(id, person_id FK UNIQUE, angle JSON, subject, body, facts_used JSON, generator, created_at, updated_at)
deliveries(id, draft_id FK, idempotency_key UNIQUE, transport, delivered_to, intended_for,
           status CHECK IN('captured','delivered','failed'), error, raw_message, at)
outreach(person_id PK FK, status, follow_up_on, notes, updated_at)
events(id, person_id FK, kind, detail, at)
settings(key PK, value)                                               -- template, α weight
```

## 11. API
| Method | Path | Purpose |
|---|---|---|
| POST | `/api/profile/cv` | upload → extracted facts with excerpts (not yet saved) |
| GET / PUT / DELETE | `/api/profile` | read · save confirmed facts + answers · **reset** |
| GET | `/api/people?alpha=&sector=&stage=&q=&contacted=` | ranked list: both scores, top reason, evidence count |
| GET | `/api/people/{id}` | dossier: facts by kind with sources, score breakdown, angles, email findings |
| POST | `/api/drafts` `{person_id, angle_id}` | create/replace a draft from the chosen angle |
| PATCH | `/api/drafts/{id}` | edit subject/body only |
| POST | `/api/drafts/{id}/regenerate` | new phrasing, same facts |
| POST | `/api/drafts/{id}/test-send` `{idempotency_key}` | deliver to TEST_INBOX via the configured transport |
| GET | `/api/drafts/{id}/eml` | export (To = test inbox) |
| GET | `/api/outbox` | captured/delivered test messages |
| POST | `/api/outreach/{person_id}/status` `{to}` | validated status transition + event |
| PATCH | `/api/outreach/{person_id}` | notes, follow-up date |
| GET | `/api/outreach` | pipeline + funnel counts |
| GET | `/api/data/coverage` · `/api/companies` | Data page |
| GET / PUT | `/api/settings` | template, α |
| GET | `/api/health` | db, transport, LLM availability (drives UI badges) |

## 12. Screens (5, consolidated)
Left sidebar: **Background · Discover · Messages · Outreach · Data**. Every screen has loading skeletons, an empty
state with a next step, inline errors with retry, and toasts.
1. **Background**: one card per step (upload → 3 questions) → **"What we understood"**: fact chips grouped by
   kind, each with its excerpt; confirm/edit/remove; manual entry; reset.
2. **Discover**: header "N founders ranked for you", **α slider**, filters (sector, stage, not contacted), search;
   **Table** (Rank · Founder · Company · Sector · Stage · Career fit · Shared · Top reason) or **Dossier**
   split-view. The dossier has **Why this person?** (reasons with evidence links), Angles, Company, Background,
   Experience, Education, Email (evidence label + explanation), Sources. Unknowns are shown as unknown.
3. **Messages**: drafts list → angle picker → editor → **Facts used** panel → Test send / Export → **Test outbox**
   tab. Template settings live in a panel here.
4. **Outreach**: funnel strip (Drafted → Sent → Replied → Call, conversion %), "Follow-ups due", pipeline table
   with status menu, notes, follow-up date, timeline drawer. "Simulated" badge.
5. **Data**: coverage cards (companies, founders, % with education/employer/stack facts, sources by kind),
   startup table with why-selected + sources + retrieved dates, and the **email discovery report** (aggregates).

Visual direction: our own, calm and readable (neutral surfaces, one accent colour, initials avatars, no photos or
logos of real people). No dark mode or animations until the product works.

## 13. Security and robustness checklist
- No secrets in the repo (`.env.example` only; `.env`, `*.db`, `data/cache/` and the email findings are gitignored).
- Bound to `127.0.0.1`. CORS only allows the dev origin. Single-user. Not to be hosted publicly without per-user
  isolation (stated in the README).
- Uploads: size, magic bytes, page and character caps. Parsing errors → 4xx with a message.
- Pydantic on every body (lengths, enums, email format). Parameterised SQL. FK enforcement. UNIQUE constraints.
  Transactions around multi-row writes.
- Outbound fetches (pipeline): https only, public IPs only (SSRF guard), ≤3 redirects re-checked, 10 s timeout,
  robots.txt, rate limit, cache, generic User-Agent with no personal details.
- Mailer: recipient fixed server-side; idempotency; failures recorded.

## 14. Review feedback → what I did with it

| Review point | Decision |
|---|---|
| Wiki sources are notability-biased; use primary sources | **Adopted.** Official sites first; wiki is enrichment; deliberate stage mix |
| 30–50 startups, richer profiles | **Adopted** |
| Extra fields (stage, team size, product, stack, careers, why, source, date) | **Adopted**, as sourced facts only; team size only when a source states it |
| Generation ≠ finding ≠ verification; no arbitrary % | **Adopted**: evidence-level labels with "what this proves" |
| Real-sample email report; don't commit guessed addresses | **Adopted**: aggregates + redacted examples |
| Cost per 1,000 with three denominators + labour | **Adopted**, measured inputs; provider prices only from dated pricing pages |
| Split connection vs career relevance; α slider | **Adopted**. Weights rebalanced; student-friendly |
| No weak inferences (HQ ≠ founder city; AI ≠ Python) | **Adopted**: signals need specific evidence types |
| Outreach angle before email | **Adopted** as the core differentiator |
| LLM guard insufficient | **Adopted**: sentence-level support + claim-pattern blocklist + fallback; framed honestly as risk reduction |
| Remove `ALLOW_REAL_SENDS`; exports must not bypass | **Adopted** |
| Local capture so no credentials are needed | **Adopted** as a built-in capture transport (no separate SMTP server process) |
| Delivery events ≠ outreach status | **Adopted**; status labelled simulated |
| Idempotent send, SMTP failure handling | **Adopted** |
| CV: 5+ structures, scanned/malformed, excerpts | **Adopted**: 6 synthetic fixtures; excerpts per fact |
| FK, uniqueness, transactions, pinning, retrieval dates, SSRF guard, separate edit vs status, reset, localhost bind | **All adopted** |
| Don't host publicly without isolation | **Adopted**: local + demo video |
| Drop birthplace | **Adopted** |
| Consolidate screens | **Adopted**: 7 → 5 (dashboard merged into Outreach, dossier inside Discover) |
| Failure-mode tests + persona evaluation | **Adopted** (section 15) |
| Experiments narrative in the methodology | **Adopted**: `docs/EXPERIMENTS.md` kept as we go |
| Walkthrough prep | **Adopted**: `docs/WALKTHROUGH.md` Q&A |
| Multi-select bulk generation "optional" | **Kept but small**: drafts are cheap and deterministic; the angle defaults to the strongest |
| Mailbox-level SMTP probing | **Deprioritised**: opt-in on a handful of founders only if port 25 is reachable; otherwise documented, not faked |
| Review's illustrative scores / calculator numbers | **Not used**: our numbers come from our own runs |
| "Engineering blogs as a high-priority source" | **Adopted with a time box**: 1–2 talking points where a blog exists; coverage reported, not forced |

## 15. Testing
| Layer | What |
|---|---|
| Unit | section detection + extractors on 6 fixtures (no invented employer for the student) · institution aliases · each scoring signal needs its evidence type · angle construction · composer only uses packet facts · LLM validator rejects the known claim patterns · evidence-level assignment (published / pattern / MX / catch-all) with mocked DNS/SMTP · SSRF guard · status-transition rules |
| API (TestClient, temp DB) | full flow: upload → confirm → rank → dossier → draft → edit → test-send (capture) → outbox → status transitions → persistence after "restart" |
| Failure modes | no education in CV still ranks · founder with no bio shows unknown · user with zero shared background still gets career-fit results · unknown email labelled unknown · catch-all never shown as verified · LLM unavailable → template · client-supplied founder address ignored by send · double send → one delivery · SMTP failure → draft kept, failure recorded · source API down → snapshot still seeds |
| Persona eval | 3 personas vs real DB: top-10s differ; reasons cite real facts; results in docs |
| Data | pipeline validation (every fact sourced + dated; no dupes) |
| Frontend | `tsc --noEmit`, lint, `vite build` |
| E2E | click-through of all 5 screens in a real browser + screenshots |
| Fresh clone | follow the README from a clean clone on this machine |
| Real send | you, with your app password (optional; capture covers the demo) |

## 16. Repo layout
```
overlap/
├─ README.md · .env.example · .gitignore
├─ docs/ METHODOLOGY.md · EXPERIMENTS.md · EMAIL_REPORT.md · MAPPED_NOTES.md · WALKTHROUGH.md · PLAN.md · screenshots/
├─ backend/
│  ├─ requirements.txt (pinned) · requirements-dev.txt · pyproject.toml (ruff, pytest)
│  ├─ app/ main.py config.py db.py schema.sql
│  │   profile/ matching/ compose/ emails/ outreach/ data/   (each: router.py, service.py, models.py)
│  ├─ pipeline/ fetch.py extract.py enrich.py validate.py build.py   + scripts/email_report.py
│  ├─ data/ seed.csv · curated/*.json · startups.json   (cache/ gitignored)
│  └─ tests/ fixtures/ (generated CVs, personas) · test_*.py
└─ frontend/ src/ api.ts · components/ · pages/ (Background, Discover, Messages, Outreach, Data)
```

## 17. Execution order (risk first)
| When | Step | Done when | Est. |
|---|---|---|---|
| Sat night | **1. Criteria + candidate list** → your approval | seed.csv with why_selected, 30–50 rows | 1 h |
| Sat night | **2. Pipeline + curation** | startups.json validates; coverage numbers in EXPERIMENTS.md | 3 h |
| Sat night | **3. Email discovery on the real sample** | EMAIL_REPORT.md with measured counts + cost model | 2 h |
| Sun | 4. Backend core: schema, seed, profile + CV fixtures | fixture tests green | 3 h |
| Sun | 5. Matching + angles + composer + persona eval | unit + persona tests green | 2.5 h |
| Sun | 6. Drafts, deliveries, outreach state machine | API flow + failure tests green | 1.5 h |
| Sun | 7. Frontend, 5 screens, all states | tsc/lint/build clean; E2E click-through | 5 h |
| Mon AM | 8. E2E fixes, fresh-clone test, screenshots | README steps work from a clean clone | 2 h |
| Mon AM | 9. *(stretch)* Ollama rewrite + validator | real local run + validator tests | 1.5 h |
| Mon | 10. METHODOLOGY.md, README, Tally note, WALKTHROUGH.md | every brief line checked | 2 h |
| Mon ≤4 PM | 11. **You**: Google Doc, demo video, optional real send, submit | links verified | 1 h |

**Cut order if time runs short:** Ollama → bulk select → template editor → Table view (keep Dossier) → stack
signal. **Never cut:** real data, email report, the whole flow working, test-only sending, the methodology doc.

## 18. Out of scope (goes in "Beyond the product")
Inbox sync and reply classification · learning from replies · alumni / warm-intro graph · recent-founder-activity
hooks · follow-up sequences and scheduling · multi-user with auth + Postgres + job queue for the pipeline ·
deliverability (SPF/DKIM, throttling). **North star:** meaningful career conversations started per active user,
not emails sent. Supporting metrics: recommendation acceptance, draft edit distance, contact coverage at ≥
pattern-supported, reply rate, interview conversion.

## 19. Decisions (settled 5 Dec)
- **Target user (drives the dataset):** SDE, Full-Stack and Applied-AI engineering internships. Sectors: AI
  infrastructure, developer tools, B2B SaaS, fintech. Early and growth stage first. Bengaluru first, then other hubs.
  Rough mix for ~40: AI/AI infra 14 · devtools 10 · B2B SaaS 10 · fintech 6; ~45% early, ~40% growth, ~15% late.
- **Ollama:** stretch only; never a dependency of the core.
- **SMTP mailbox checks:** a limited experiment, only where the server allows it, no message sent, never at scale.
  Reported honestly if blocked. Acceptance ≠ deliverability.
- **Folder:** `D:\Projects\Hack\overlap`. **Hosting:** GitHub + local setup + demo video.

## 20. Final corrections (frozen scope; overrides earlier sections where they conflict)
1. **Fresh clone must demo well without exposing addresses.** `startups.json` carries a per-founder *email
   evidence summary* (evidence flags + redacted address like `a•••@domain.in`). `make`-style commands reproduce
   discovery locally. Tests use a synthetic email fixture.
2. **Real test send:** capture stays the zero-credential default, plus **one real SMTP delivery to your own inbox**
   before submission (you supply the app password locally), shown in the demo.
3. **Never overwrite user edits.** Bulk generation skips founders that already have a draft. Regenerate is explicit
   and asks for confirmation when the draft has been edited (`drafts.edited` flag).
4. **Zero supported angles is a valid state.** Offer a clearly labelled *company-interest* email built from known
   company facts. Never manufacture common ground.
5. **Minimum useful founder profile:** sourced identity + role, company product + sector, and ≥1 background fact
   (education/employer) or technical talking point. Measure and report the share of founders that meet it.
6. **Unknown ≠ mismatch.** Each signal is `match` / `no_match` / `unknown`. The UI and reasons show unknowns, and the
   score reports evidence coverage alongside the number.
7. **Shared background is normalised:** points are a capped sum (institution 50, employer 40, interest 20, city
   10, cap 100), justified as "one strong tie is enough". **No double credit:** one user fact can support only
   one career-fit signal.
8. **Career-fit floor:** founders below a minimum career fit (default 20) are ranked after the rest, unless the
   user moves the slider to shared background. Weights are decided from the persona experiment, not assumed.
9. **Ranking quality is judged, not just diffed:** for each persona I label the founders relevant/irrelevant by
   hand *before* looking at the rankings, then report precision@5/@10.
10. **Email evidence is stored as separate dimensions**: `published`, `pattern`, `domain` (MX), `mailbox`
    (SMTP), each with its own value and source. The UI label is derived from them. Cost metrics report
    inferred-address yield and mailbox-verified yield separately.
11. **Facts can have multiple sources** (`fact_sources` join). `retrieved_at` (when we fetched it) is kept
    separate from `published_at` (when the source says it was written, if known).
12. **Reset profile** deletes the profile, profile facts, drafts, deliveries (incl. raw messages), outreach rows
    and events.
13. **Idempotency:** keys are reserved transactionally before sending. After an ambiguous SMTP failure we record
    `unknown` and never auto-retry. We don't promise exactly-once delivery.
14. **A failed LLM validation never auto-inserts the rewrite.** It is only ever a highlighted suggestion.
15. **The ranked list is mandatory:** the cut order may simplify the Table view but never remove the ranked list.
16. **Dataset milestones:** **10** fully sourced → prove the vertical slice → **25** → **~40**. Dataset size
    never blocks backend/frontend work.

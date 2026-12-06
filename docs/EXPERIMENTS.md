# Experiment log

Real runs only. Each entry: hypothesis → experiment → result → decision. Re-run commands are given so the numbers
can be reproduced.

---

## E1. Wikidata as the startup source (5 Dec)
- **Hypothesis:** Wikidata (CC0, structured) can provide Indian startups + founders + founder education.
- **Experiment:** `docs/experiments/wikidata_india_founded_by.py`, then `wikidata_notable_with_founder_bios.py`.
- **Result:** `country=India ∧ founded by ∧ inception≥2008` → 425 companies, mostly film studios, NGOs and
  political parties. Adding an English Wikipedia article + HQ in India + not dissolved → 168 companies, only ~20
  tech startups. Razorpay, CRED, Swiggy and Zepto have no "founded by" statement.
- **Decision:** Wikidata can't be the foundation (notability bias towards late-stage companies, sparse founder
  links). At most secondary enrichment.

## E2. Official company sites as the primary source (5 Dec)
- **Experiment:** `python -m pipeline.fetch` on 10 seed startups (SSRF-safe fetcher, robots.txt, 1 req/s/host,
  cached). 114 requests, 116 s.
- **Result:** 6/10 sites name their founders on public pages (SigNoz, Appsmith, Sarvam, TrueFoundry, Cashfree,
  Zluri). TrueFoundry has rich bios (UC Berkeley MS, Facebook ML lead, WorldQuant). SigNoz **publishes founder
  emails**, and the second founder's mailto link points at the first founder's address (display text and href
  disagree, a real-world data-quality trap). Hasura, Juspay, Atlan and Portkey name no founders on the fetched
  pages. **Zluri's own blog says it was acquired by Infotech**, so it fails "independent startup".
- **Decision:** official sites are good for verification and product/careers facts, but too slow as the *discovery*
  source. Acquisition status needs an explicit check.

## E3. Wikipedia API for enrichment (5 Dec)
- **Result:** HTTP 403 with our generic User-Agent. Wikimedia's policy requires contact details in the UA, and
  we don't put personal contact info into automated requests.
- **Decision:** drop Wikipedia from the critical path.

## E4. Existing startup datasets (5 Dec)
Downloaded to `backend/data/raw/` (gitignored, not redistributed). Measured with
`python -I docs/experiments/measure_datasets.py`. "Target sector" = AI / devtools / data / SaaS / fintech /
security keywords in tags or description.

| Source | What it is | Target-sector Indian cos | Website | Founder named | Founder bio | Bio→education | Bio→past employer | Licence / terms |
|---|---|---|---|---|---|---|---|---|
| [Startup Portfolios API](https://github.com/yigitmeteozcan/startups) `by-country/india.json` | 12 accelerator portfolios, refreshed daily (last 2026-12-04) | 323 (of 474 not exited) | 83% | 68% of cos | 49% of founders | 49% of bios | 39% of bios | code MIT; data aggregated from accelerator sites (incl. YC, whose terms restrict scraping) |
| [datahiveai/ycombinator-companies](https://huggingface.co/datasets/datahiveai/ycombinator-companies) | YC companies + up to 6 founders, snapshot 2025-09 | 116 active | 100% | 249 founders | 76% | 50% | 28% | CC BY-NC (no commercial use); derived from YC |
| [Arthaive](https://github.com/kunthive-Labs/Arthaive) `data/funding-data.ts` | 14,739 Indian funding deals 2005 → 2026-06, each with a source article URL | 2,346 cos; **480 with a round since 2024** | — | — | — | — | — | **CC BY-SA 4.0** for the factual records (not the source articles) |
| [AwesomeIndiaStartups](https://github.com/rshetye/AwesomeIndiaStartups) | 286 deep-tech startups, community curated | 286 rows | yes | yes | — | — | — | BSD-3; last update 2024-03 (stale funding) |
| [Startup India 2026](https://huggingface.co/datasets/YashJO/startup-india-2026) | 31,867 DPIIT-recognised startups | (schema only) | 42% | — | — | — | — | Apache-2.0; no founders |

Details from the run: Arthaive's target-sector companies with a 2024+ round: Seed 110, undisclosed 96, Series A 63,
Pre-Seed 57, Pre-A 42, Debt 35, B 28, C 12. Cities: Bengaluru 156, Mumbai 61, Gurugram 58. Overlap between sets by
normalised name: accelerators ∩ YC-HF 80, accelerators ∩ Arthaive(2024+) 14, YC-HF ∩ Arthaive(2024+) 4. The
accelerator set skews to very early companies, while Arthaive covers funded seed→growth companies. They
complement each other.

**Decision:**
1. **Discovery pool** = Arthaive 2024+ target-sector companies (clean licence, recency = "still active and
   funded" signal, stage) ∪ accelerator India target-sector companies (founder names + bios as *pointers*).
2. **Selection** is ours: target sectors, early/growth stage, Bengaluru first, not acquired, has a website.
   Each pick gets a written `why_selected`.
3. **Founder facts** are stored as short derived facts (institution, past employer, role), each linked to the page
   it can be checked on (company site, accelerator company page), never as copied bio prose. The official site
   is preferred whenever it states the fact.
4. No third-party dataset is redistributed in the repo. Arthaive-derived stage/round facts carry CC BY-SA
   attribution.

## E5. First 10 curated startups: coverage (5 Dec)
**Question:** does the curation format (derived facts, each with its own source) give enough per founder to
personalise an email?

**Method:** `python -m pipeline.build` counts the curated files. A founder is *minimum useful* (plan §20.5) when
they have a sourced identity and role, the company has a sourced product and sector, and there is either a
background fact (education, employer, previous venture) or a company talking point.

**Result:** 10 companies, 23 founders, 150 facts after seeding (the same count on a second run, so seeding is
idempotent).
- Sectors: devtools 4, ai 4, fintech 2, saas 1 (a company can have more than one).
- Stage known for 5/10, hiring signal for 3/10.
- Founders with education 6/23, with a past employer 12/23, **minimum useful 17/23**.
- Sources: official_site 18, directory 6, careers 4, eng_blog 3, press 2.

**Takeaway:** employer is the most common shared-background signal and education is sparse, so matching must
treat "unknown" as unknown and not as "no match". B2B SaaS is underrepresented, so the next 15 should lean on
SaaS candidates from the shortlist. Check each one's own site first for acquisition or shutdown.

## E6. Ranking quality on three personas (5 Dec)
**Question:** does the two-score ranking put relevant founders first, and does it work for a student with no
work history?

**Method:** three invented personas (`backend/tests/fixtures/personas.py`): a final-year student (IIT Madras, RAG
and speech projects, wants AI/devtools), a backend engineer (ex-Shadowfax and Microsoft, Kubernetes and
observability, wants devtools/SaaS), and a product-minded generalist (IIT Delhi, UPI project, wants fintech/SaaS).
I labelled each persona's relevant companies by hand **before** running the ranking. Run with
`python -m scripts.persona_eval` from `backend/` (alpha = 0.6, 23 founders).

**Result:**
| Persona | P@5 | P@10 | Top reason for #1 |
|---|---|---|---|
| Student | 1.00 | 1.00 | You both studied at IIT Madras (Clueso) |
| Backend engineer | 1.00 | 1.00 | You both worked at Shadowfax (DrDroid) |
| Generalist | 0.80 | 0.70 | You both studied at IIT Delhi (Decentro) |

Top-10 overlap between personas: student/backend 3, student/generalist 5, backend/generalist 1. All of the
student's top 10 have a career-fit score above 0, even though they have no employers.

**Caveats:** 23 founders and labels written by the same person who wrote the scoring rules. This shows the
ranking behaves sensibly; it doesn't prove the weights are optimal. With 10 companies, P@10 mostly measures
whether the irrelevant sector is pushed down. The generalist's #5 (CodeParrot, via React ↔ frontend) is a
plausible but weak match.


**Rerun on the full 90-company set (5 Dec, after the importer):** P@5 0.80 / 0.60 / 0.40, P@10 0.40 / 0.50 /
0.30 (student / backend / generalist). The labels still cover only the original 10 companies, so imported
companies count as irrelevant. The unlabelled founders in the top 5 (Lab0 for the student via IIT Madras;
Coulomb AI for the backend engineer via observability; GroMo, FrontPage and AlgoTest for the generalist via IIT
Delhi and fintech) all look reasonable, but labelling them after seeing the ranking would make the score
meaningless, so they stay unlabelled. **Change made:** "APIs" no longer counts as a stack topic. A generic
FastAPI ↔ APIs match was putting Bolna above founders who shared the student's college; with it removed the
student's top 5 leads with IIT Madras ties (student P@5 1.00 → 0.80, because an unlabelled IIT Madras founder
took the freed slot). Regression test: `test_generic_api_skill_is_not_a_stack_match`.

## E7. AI-written emails on Groq, run 1: GPT-OSS 20B (5 Dec)
**Question:** how often does a hosted open-weight model write an email that passes the fact checker, and how
often does a passed email still say something untrue?

**Method:** `python -m scripts.ai_eval 10` from `backend/`: the three E6 personas × their top 10 founders
(30 emails), `openai/gpt-oss-20b` on Groq's free tier, reasoning effort low, strict JSON schema, one retry with
the checker's errors, then the template. I then read every email that passed. Full output with each attempt's
errors: `docs/experiments/e7_run1_gpt-oss-20b.md`.

**First contact (3 trial emails, before any fix):** 0/3 passed. The model wrote fact ids inline ("(U1, F2)"),
which the checker read as unsupported names; it dropped `fact_ids` on the ask sentence, so Groq's strict schema
rejected the reply (HTTP 400 `json_validate_failed`); and the free tier's 8,000 tokens/minute ran out after
about three emails. Fixed: ids are stripped before checking, the prompt says the ask's list is empty, a schema
miss gets another attempt, and a short `retry-after` on 429 is waited out once.

**Result (30 emails, after those fixes):**
| | |
|---|---|
| Written by AI (passed the checker) | 24/30 (80%): 13 first try, 11 after one retry |
| Template fallback | 6: 4 rate limit (free tier), 2 failed the checks twice |
| Pass rate where the model actually answered | 24/26 (92%) |
| Latency per email incl. retry | p50 8,981 ms, p95 18,061 ms |
| Tokens per email | mean 1,779 |
| Words per AI email | mean 76 |

What the checker caught on first attempts (and the retry fixed): borrowed experience ("scalable services",
"monitoring solutions", "several applications"), names not in the cited facts (`Microsoft` in a project
sentence, `Kubernetes` in a subject), "leading", a common-ground sentence not citing the angle's evidence.

**Hand check of the 24 passed emails:** about 10 still contained a claim that would be untrue or unsupported if
sent. By pattern: a personal project placed at an employer ("At Microsoft I built kube-cost"; one invented "At
Microsoft I led a Go microservice…") in 4 emails; a student called a graduate, or "we both … graduating in
2022" using the founder's year (3); self-praise not in the CV ("I specialize in Kubernetes", "worked
extensively with Prometheus", "my passion for generative video") in several; empty praise ("is reshaping
fintech in Delhi", "shaping the future of enterprise automation") in 4. None invented a company fact or a
number.

**What changed:** checker rules for each pattern (employer–project links must be in one sender fact, the
self/empty-praise words, graduate/alum, interests that only appear in company facts, founder-only years in
"we both" sentences), each with a regression test that fails on the old checker (10 of 11 new cases).

**Caveats:** one person wrote the personas, the checker and the hand check. "About 10" is my count; several
are judgment calls (is "React expertise" an overclaim for someone who lists React as a skill? I counted it).
The rerun with the new checker and the 120B comparison are E7 run 2.

## E7 run 2. GPT-OSS 20B vs 120B with the stricter checker (5 Dec)
**Method:** same 30 persona × founder pairs as run 1, both models on Groq's free tier, checker with the run-1
rules. Rate-limited emails wait 60 s and are generated again, so the free tier's per-minute cap doesn't count
against a model. I read every email that passed. Reports: `docs/experiments/e7_run2_gpt-oss-20b.md`,
`e7_run2_gpt-oss-120b.md`.

| | GPT-OSS 20B | GPT-OSS 120B |
|---|---|---|
| Passed the checker (AI email) | 22/30 (73%) | 25/30 (83%) |
| First try / after one retry | 8 / 14 | 8 / 17 |
| Template fallback (failed checks twice) | 8 | 5 |
| Latency per email incl. retry, p50 / p95 | 2.1 s / 11.4 s | 3.5 s / 22.3 s |
| Tokens per email (mean) | 2,175 | 2,454 |
| Words per AI email (mean) | 77 | 79 |
| Hand check: passed emails with an unsupported claim | 3/22 | 4/25 |
| Hand check: skill attached to a project the CV lists separately | ~6 | ~4 |

The stricter checker cut the run-1 hand-check rate (about 10/24) to about 1 in 7 for both models, at the cost of
more retries and fallbacks for 20B (80% → 73% AI-written).

**What still got through.** 20B: "my enthusiasm for generative video" (borrowed from company facts), "handling
UPI link generation and user authentication" (invented detail), "is shaping the devtools landscape" (empty
praise). 120B: "At Microsoft I have worked with Kubernetes, Go, and Prometheus" and "At Microsoft I've been
working with … and contributed to kube-cost" (skills and project tied to an employer with verbs the rule didn't
cover), a backend engineer called "a student", "we both spent time at Shadowfax building backend services", and
PaperPal described as "a full-stack app using React on the frontend and FastAPI on the backend". Three of these
patterns now have rules and tests (employer + "worked with/contributed to/used", "enthusiasm/excitement for",
"shaping the"). Invented detail inside an otherwise grounded clause ("user authentication") is not something a
rule can catch; it is the main remaining risk and why the user reviews every draft before a test send.

**Decision:** keep **GPT-OSS 20B** as the default. Its hand-check error rate is the same as 120B's, its p95
latency is half, and a failed draft falls back to the template, which is accurate by construction. 120B is one
setting away (`LLM_MODEL=openai/gpt-oss-120b`) if a higher AI-written share matters more than speed.

**Caveats:** 30 pairs, three invented personas, one reviewer; the skill-to-project count is a judgment call, so
it is reported separately and approximately. Each run was made once; Groq output varies between runs.

## E8. Founder email sources beyond official pages (6 Dec)
**Question:** official pages gave evidence for only 8 of 204 founders (4%). Which other free, terms-respecting
sources find more, and what do they cost?

**Method:** each candidate source was spiked on all 90 domains, and the ones that paid off went into
`pipeline.emails`. A final cold run measured the result, and every new match was checked by hand.

| Source | What it is | Result | Kept? |
|---|---|---|---|
| DMARC `rua`/`ruf` (`_dmarc.<domain>` TXT) | Mailbox the company names for mail-authentication reports | 73 of 90 domains publish DMARC; 7 founder addresses, 1 `founders@`, ~10 staff addresses that reveal the naming convention | Yes |
| SOA zone contact | DNS zone admin address | 2 on-domain, 1 founder | Yes (free with the DMARC lookup) |
| Terms, legal, grievance, press pages | IT Rules 2021 Grievance Officer notices and legal pages | +169 pages read, +20 on-domain addresses (mostly role inboxes); no new founder match this run | Yes (cheap, and the IT Rules make it a standing source) |
| Gravatar (SHA-256 of candidate, `d=404`) | Avatar exists only for an address the owner verified | 6 founders confirmed among 586 top-3 candidates; same 6 when checking up to 6 per founder | Yes |
| keys.openpgp.org | Published PGP keys by exact address | 527/586 rate-limited (429), 0/59 hits | No |
| RDAP | Domain registration contacts | Registrar privacy proxies only (sample of 4) | No |
| GitHub commit metadata | Author emails in public commits | Found a founder address in a spike | No: GitHub's Acceptable Use Policy forbids using its data for unsolicited email or recruiters |
| foundersemail.xyz / .com (suggested) | Founder email database | .xyz doesn't resolve (NXDOMAIN); .com didn't respond | Not usable |

**Result** (final cold run, all 204 founders):
- **Above "domain OK": 8 → 30 founders (4% → 15%).** Published 5 → 13; registered (new) 6; pattern supported
  3 → 11.
- **Unknown:** 2 → 0. MX lookups now retry on timeout; one slow answer had labelled Razorpay "unknown".
- **Cost:** 1,579 → 3,476 HTTP requests, but wall-clock 1,370 s → 372 s. Companies now run 8 in parallel,
  with a per-host lock that keeps every site at one request a second; Gravatar, a CDN, gets 5 a second.
- **Requests per founder with real evidence:** ~197,000 → ~116,000 per 1,000.

**What I learned.** The best evidence wasn't on the website at all. A founder who sets up Google Workspace
points DMARC reports at their own inbox and never thinks of it as publishing their address. Identity is still
the weak link: most hits are first-name addresses, so the app says "likely", and checking the full name beside
the address is the next improvement.

### E8 round 2. Founders' own posts and the company's past pages (6 Dec, evening)
**Question:** after DNS and Gravatar, 172 founders were still "domain OK". Do public places where founders
write their own address, or older copies of the company's site, add more?

| Source | Spike (first ~40 companies unless noted) | Kept? |
|---|---|---|
| Hacker News (official Algolia API) | Founder addresses at 5 companies in the first 45 | Yes |
| Internet Archive CDX + raw snapshots of the company's own team/about/contact pages | 5 on-domain addresses at 2 of 9 companies; slow (10–30 s per index query, an outage mid-spike) | Yes, max 4 snapshots per company, 1.5 s between requests, 45 s timeout |
| Common Crawl index | Same pages the archive gives, but needs byte-range WARC reads | No: duplicate of the archive |
| arXiv search, podcast directory (iTunes Search) | 0 founder addresses | No |
| MCA company master data (data.gov.in) | No email column; the MCA portal shows email only behind a captcha | No (won't bypass a captcha) |
| PyPI / npm maintainer emails | Not run | No: terms not checked |

**Result** (final cold run, 204 founders):
- **Above "domain OK": 30 → 38 (15% → 19%).** Published 13 → 20 (Hacker News 6, archived page 1);
  registered 6 → 5 (a Razorpay founder moved up from a Gravatar hit to his own 2015 HN post); pattern supported 11 → 13.
- **Identity check, new:** of 20 published matches, the full name is beside the address for 2, first name and
  a founder title for 2, and 16 rest on the naming convention.
- **Cost:** 3,476 → 3,774 requests, 372 s → 566 s (the archive is slow). Per 1,000 founders with evidence:
  ~116,000 → ~99,000 requests.
- **Age matters:** two HN hits are from 2014 and 2015, so the dossier's best-route line flags evidence 3+ years
  old and suggests a fallback.

**What I learned.** The two new sources are where founders *chose* to share an address, which makes them better
evidence than a guess but older than a DNS record. Recording the date with every hit turned out to matter as
much as finding the hit.

## E12. How good are the address guesses? (6 Dec)
**Question:** for the 80% of founders without evidence, the app shows a ranked list of guesses. How often is
the first one right?

**Method:** `python -m scripts.email_guess_eval`. Leave-one-out on the 25 founders whose real address we know:
hide it, rank guesses two ways (the fixed convention order, and the order a co-founder's known address would
give), and record where the real address lands. Registered founders were found by checking guesses in order,
so they favour the prior and are reported separately. Only aggregates are printed.

| Ground truth | n | Top-1 (prior) | Top-1 (with co-founder evidence) | In list at all |
|---|---|---|---|---|
| Published | 20 | 18 (90%) | 18 (90%) | 20 |
| Registered | 5 | 5 (100%) | 5 (100%) | 5 |

The two misses use `last@` and `firstl@`; `first@` is the convention at 18 of 20. Co-founder evidence didn't
change any rank here because every company that had one also used `first@`.

**What I learned.** At Indian startups of this size, `first@` is so dominant that the guess itself is rarely the
problem: the risk is a namesake or a dead mailbox. That is why the identity check and the evidence date get
more space in the UI than the guess ranking. Caveat: 20 is small, and published founders may not represent the
ones who keep their address private.


## E10. Free method vs a commercial finder (Hunter) (6 Dec)
**Question:** the free method leaves about 80% of founders at "domain OK" with a guess. Would a paid finder do
better on them, and does it agree with us where we already know the answer?

**Method:** `python -m scripts.hunter_compare 20`, on a fresh cold discovery run (same counts as the committed
report: 20 published, 5 registered, 13 pattern supported, 164 domain OK). Hunter's Email Finder (free tier, 50
credits; a credit is charged only when it finds an address) was asked about two groups: all 25 founders whose
address we know, and a seeded random sample of 20 "domain OK" founders. Only aggregates are printed.

| Group | Hunter found | Same as ours | Hunter's verification | Hunter cited a public source |
|---|---|---|---|---|
| Known (published 20, registered 5) | 24 of 25 | 20 of 24 | accept-all 19, valid 5 | 18 of 24 |
| "Domain OK" sample | 16 of 20 | 14 of 16 (our first guess) | valid 10, accept-all 6 | 9 of 16 |

40 credits used.

**What I learned.**
- Where we know the address, Hunter agrees 20 times out of 24. The 4 disagreements are all published
  founders, where we have a dated source for ours; I didn't spend more credits to find out which of Hunter's
  sources is newer.
- On the "domain OK" founders, Hunter's answer is our own first guess 14 times out of 16. A paid finder rarely
  gives a different address here (2 of 20); what it adds is a mailbox check. It called 10 of 20 "valid". The
  other 6 sit on accept-all servers, where nobody can tell from outside.
- Most known founders are on Google Workspace, which Hunter reports as accept-all, so for them its "valid"
  label isn't available either.
- So the hybrid is worth it for verification, not for discovery: about $11 per 1,000 founders (810 unresolved
  × 80% found × $0.017), and it would turn roughly half of the guesses into verified mailboxes.

**Caveats:** 20 and 25 are small samples. Hunter's verification runs its own mail-server checks, which Overlap
deliberately doesn't do itself.

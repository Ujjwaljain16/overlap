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


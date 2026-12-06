# Submission notes (answers for the Tally form)

**Repo:** https://github.com/Ujjwaljain16/overlap · setup in [README.md](../README.md) (runs locally, no keys
needed) · full write-up in [METHODOLOGY.md](METHODOLOGY.md).

## The database

**90 Indian startups, 204 founders, 847 facts, every fact linked to its source** (233 source pages: official
sites, careers pages, engineering blogs, accelerator/YC directory pages, funding news).

Sectors: AI 42, B2B SaaS 43, fintech 40, developer tools 14 (a company can be in more than one).

How it was sourced:
- **10 companies hand-researched** from their own sites, careers pages, engineering blogs and funding
  coverage. Short derived facts ("IIT Bombay", "ex-Atlassian", "hiring backend engineers"), each with its URL
  and retrieval date; no copied bio text.
- **80 companies imported** from free, public datasets: accelerator portfolios (Startup Portfolios API), the YC
  companies dataset and Arthaive funding records. Merged by company name; acquired and inactive companies
  dropped; founder bios turned into derived facts (college, past employer) by conservative rules that I
  checked by hand.
- I measured each candidate source before using it (Wikidata, Wikipedia, Startup India and others were tried
  and dropped; see EXPERIMENTS E1–E5).
- Missing data stays "unknown". It never counts as a mismatch in the ranking.

## Founder emails

**Method (no paid tools, nothing sent, no mailbox probing):**
1. Read up to 14 pages on each company's own domain (home, about, team, contact, careers, privacy policy,
   security.txt), honouring robots.txt at one request per second per host.
2. Extract on-domain addresses (plain, `mailto:`, Cloudflare-obfuscated, "name [at] domain").
3. Match an address to a founder by naming convention. A founder's published address also reveals the
   convention for their co-founders.
4. Do one MX lookup per domain to see whether it receives mail and which provider hosts it.
5. Label each founder with the strongest evidence that exists: **published**, **pattern supported**, **domain
   OK (mailbox unknown)**, **no mail routing**, or **unknown**. The app shows the label and what it does and
   doesn't prove; full addresses stay in the local database, and the repo shows redacted forms only.

**Result on the real sample (all 90 companies, 204 founders, cold run):**
- 454 official pages read (14 skipped because robots.txt disallows them); 139 on-domain addresses found, 97 of
  them role inboxes (hello@, careers@).
- **Published: 5 founders (2%)**, at SigNoz, Cardboard, Kailash Labs and Retape. **Pattern supported: 3 (1%)**.
- **Domain OK, mailbox unknown: 194 (95%)**: the domain receives mail (89 of 90 do; 79 on Google Workspace),
  and the app shows convention-based guesses clearly labelled as guesses. **No mail routing: 2.**
- Every published match was checked by hand. Three are first-name addresses used as the company contact; the
  name fits a founder, but the full name isn't beside the address, so the report calls identity likely, not
  proven.
- Full report with per-company (redacted) results: [EMAIL_REPORT.md](EMAIL_REPORT.md).

**Cost per 1,000 founders:** about **7,700 HTTP requests and 1.9 hours of machine time, ₹0**, measured on
this run (1,579 requests, 90 DNS lookups, 1,370 s for 204 founders). Per 1,000 founders *with* evidence
stronger than "domain OK" it is about 197,000 requests, because the yield is low; that second number is the
honest one. Human review time per founder wasn't measured.

A commercial finder (e.g. Hunter, about $0.017 per found email on the yearly Starter plan) would only be
worth paying for the founders this free pass leaves at "domain OK". See METHODOLOGY §7.

## Safety
Every send goes to the user's own test inbox; the recipient is fixed on the server. No founder was emailed.
No API keys are in the repo.

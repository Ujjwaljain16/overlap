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

**The idea:** founders rarely publish their address on the website, but their company's own infrastructure
gives it away. Every source below is public by design, nothing is sent, and no mail server is probed.

**Method (free tools only):**
1. **Official pages:** up to 20 per company (home, about, team, contact, careers, privacy, terms, legal,
   **Grievance Officer** pages, which India's IT Rules make companies publish, press, `security.txt`).
   robots.txt honoured, one request per second per site.
2. **The company's own DNS:**
   - **DMARC records** (`_dmarc.<domain>`): companies name the mailbox that receives their email-authentication
     reports, and at small startups that is often a founder. This was the best single source.
   - **SOA zone contact.**
   - **MX lookup:** does the domain take mail, and which provider hosts it.
3. **Match addresses to founders** by naming convention. A founder's address reveals the convention for
   co-founders; staff addresses (often from DMARC) order the guesses when no founder address exists.
4. **Gravatar confirmation:** the top guesses are hashed (SHA-256) and looked up on Gravatar's public API.
   Gravatar only shows an avatar for an address its owner verified, so a hit proves the mailbox is real. Only
   the hash leaves the machine.
5. **Hacker News:** HN's official search API finds posts mentioning the domain; founders end *Who is hiring?*
   posts with "email me at …". Each hit keeps its post link and date.
6. **The company's own past pages:** the Internet Archive's oldest copies of its team, about and contact pages
   (early sites often listed a founder's mailbox before switching to hello@).
7. **Identity check:** is the founder's full name, or their first name plus a founder title, next to the
   address? The app says which, and suggests a **best route** per founder (direct, shared founders' inbox, or
   warm intro when the evidence is years old).
8. **Label each founder with the strongest evidence that exists:**
   - **published**
   - **registered**
   - **pattern supported**
   - **domain OK (mailbox unknown)**
   - **no mail routing**
   - **unknown**

   The app shows what each label does and doesn't prove. Full addresses stay in the local database; the repo
   shows redacted forms only.

**Result on the real sample (all 90 companies, 204 founders, cold run):**
- **38 founders (19%) have evidence stronger than "domain OK"**, up from 8 (4%) with pages alone:
  - **published 20:** DMARC 7, Hacker News 6, official page 5, archived company page 1, SOA 1;
  - **registered via Gravatar 5;**
  - **pattern supported 13.**
- **Guess accuracy, measured:** hiding each known address in turn, our first guess is right for 18 of 20
  (90%) published founders and 5 of 5 registered ones.
- 23 founders have a shared founders' inbox (`founders@`) shown as an alternative route.
- 164 are "domain OK" (89 of 90 domains receive mail; 79 on Google Workspace), and the app shows clearly
  labelled guesses. 2 have no mail routing.
- Every published and registered match was checked by hand. Most are first-name addresses: likely the founder,
  not proven, because a namesake employee is possible.
- Tried and dropped:
  - **RDAP/WHOIS:** privacy-redacted.
  - **keys.openpgp.org:** rate-limited, zero hits.
  - **GitHub commit emails:** they work, but GitHub's Acceptable Use Policy forbids using them for unsolicited
    email or recruiting.
  - **Common Crawl, arXiv, podcast directories:** no new founders; **India's company register:** no email in
    the open data, captcha on the portal.
- **Living dataset:** a weekly GitHub Action reruns discovery and commits refreshed redacted summaries, with a
  gate that blocks any full address or an outage-sized drop.
- Full report with per-company (redacted) results: [EMAIL_REPORT.md](EMAIL_REPORT.md).

**Cost per 1,000 founders:** about **18,500 HTTP requests and 0.8 hours wall-clock, ₹0**, measured on the
final run (3,774 requests, 270 DNS lookups, 566 s for 204 founders, 8 companies in parallel).
- **Per 1,000 founders *with* evidence stronger than "domain OK":** about 99,000 requests, down from 197,000
  before DNS, Gravatar and Hacker News.
- **Human review time per founder:** not measured.

A commercial finder (e.g. Hunter, about $0.017 per found email on the yearly Starter plan) would only be
worth paying for the ~81% this free pass leaves at "domain OK": at most about $14 per 1,000 founders. See
METHODOLOGY §7.

## Safety
Every send goes to the user's own test inbox; the recipient is fixed on the server. No founder was emailed.
No API keys are in the repo.

# Handoff: read this first when resuming on any machine

This repo is built incrementally and pushed after every step. If you are a person or an AI agent picking this up:

1. Read `docs/PLAN.md`: the **frozen** plan (sections 19–20 override earlier sections). Don't re-plan; build.
2. Read the **Status** and **Next steps** below, then continue from the first unchecked item.
3. After each meaningful step: run the tests, update this file, commit (small, explicit files, no AI attribution
   lines), push.

Deadline: **Mon 7 Dec 2026, 6 PM IST** (internal target 4 PM). Brief: `docs/PLAN.md` §1. Mapped study: `docs/MAPPED_NOTES.md`.

## Setup on a fresh machine
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements-dev.txt
cd ..\frontend
npm install
```
(Python 3.11, Node 22. On macOS/Linux use `.venv/bin/pip`.)

## Status
- [x] Brief analysed, Mapped studied, plan v2 frozen (`docs/PLAN.md`)
- [x] Repo scaffold: backend venv + pinned deps, Vite React-TS template in `frontend/` (untouched)
- [x] `backend/app/net.py`: SSRF-safe, robots-respecting, cached fetcher
- [x] `backend/pipeline/fetch.py` + `backend/data/seed.csv` (first 10 startups)
- [ ] Run fetch on the 10 → curate `backend/data/curated/<slug>.json` (sourced facts)
- [ ] Pipeline validate + build `backend/data/startups.json`
- [ ] Email discovery + `docs/EMAIL_REPORT.md`
- [ ] Backend API (profile/CV, matching, compose, drafts/deliveries, outreach, data)
- [ ] Frontend 5 screens
- [ ] Expand dataset 10 → 25 → ~40
- [ ] README, METHODOLOGY.md, WALKTHROUGH.md, screenshots

## Next steps (in order)
See `docs/PLAN.md` §17 for the execution order and §20 for the final corrections.

## Notes for whoever continues
- Data facts must each carry a source URL + retrieved date. Unknown stays absent. Never invent founder facts.
- Never send email to a real founder. The send path delivers only to `TEST_INBOX`.
- Individual founder email findings are gitignored; only redacted summaries are committed.
- Keep `docs/EXPERIMENTS.md` updated with real numbers from real runs only.

# Mapped (mpped.com): notes on the reference tool

The brief names Mapped as the **reference tool / inspiration** ("Build a cold-emailing tool of your own, with
mpped.com as a reference tool") and says **"Build your own version. Do not copy any tool."**
These notes record how Mapped's flow works, so we can borrow the *product ideas* and build our own
implementation, name and visual design.

Sources: the public landing page (an animated walkthrough of every step), the in-app product tour (runs on
**sample data**), and a free account after a real resume upload. Observed 5 Dec 2026.

---

## 1. Positioning
- "AI-Powered Outreach for Investment Banking Recruiting": *finds bankers relevant to you and drafts personalised
  outreach based on what you have in common.*
- Three-step promise: **Add your background → Find the right bankers → Review and send emails.**
- Directory of 20,000+ bankers, ranked against the user's profile.

## 2. Onboarding (background)
1. **"Hey, upload your resume."** Drag-and-drop anywhere, PDF.
2. Short follow-up questions, one per card:
   - *Where did you grow up, and where did you go to high school?* (hometown + high school are connection signals)
   - *What do you spend real time on outside school or work?* (sports, clubs and hobbies become connection signals)
3. **"What Mapped read"**: a side panel that fills with the facts pulled from the resume + answers.
   The user sees exactly what the matching will use.
4. Then the ranked people list, and email generation that runs **asynchronously** ("Your emails are generating
   … we'll notify you when they're ready for review", with a Cancel generation option).

## 3. App structure (left sidebar)
`Dashboard · People · Pipeline · Messages (drafts inbox) · Meetings · Profile`, plus Upgrade, Report a bug,
Send feedback, dark theme toggle, notifications and account menu. Desktop is a sidebar layout; mobile uses a
bottom tab bar.

## 4. Dashboard (analytics)
- **Ready to send (N)**: drafts waiting, each row is person · firm, with "Review all N drafts".
- Shortcuts: **Edit your email template** ("change the wording every new draft starts from") and
  **Improve your profile** ("answer a few questions so your matches and drafts have more to work with").
- **Emails sent: X of 1,000 allowed in range** (quota bar).
- **Activity heatmap** over 12 months: new leads and first sends per day.
- **Funnel** for the past 28 days, each stage with conversion % and the change vs the previous 28 days:
  **Leads → Sent (% of leads) → Replied (% of sent) → Booked (% of replied) → Completed (% of booked)**.
- People contacted each week (bar list).
- **Coffee chats**: completed count, plus "Coming up" with person + date/time.
- **Next action**: "3 follow-ups are ready to send → Review drafts".

## 5. People (ranking)
- Header: "20,000+ ranked", a **Table / Dossier** view toggle, and **View all drafts**.
- Daily nudge: **"10 more emails suggested for today" → Start** (a daily outreach habit).
- Search ("Search through a network of N people") and **Filters** (also filter by already drafted / contacted).
- **Table columns: Rank · Person · Role · Firm · Group · Location · University · Connection.**
- **Connection** is a short chip naming the shared thing (a university, a sport like "Men's Lacrosse", a club like
  "Michigan Finance Club", a past employer like "Deloitte"). The tooltip reads e.g. *"This person also went to …"*.
- Row checkboxes open a selection bar: **"N selected · Clear selection · Generate emails"** (bulk drafting).

## 6. Dossier (profile view)
- Split view: ranked list on the left, the person's dossier on the right, with a **Rank N** badge.
- Header: photo, name, title at firm, location, **connection chips** (+N more).
- **Experience** as a LinkedIn-style timeline grouped by company (logo, total tenure), each role with dates,
  duration, location and team/group (e.g. "Financial Institutions Group"). "Show more experience".
- **Education**: school logo, degree, years, activities/clubs.

## 7. Email draft
Example from the landing page walkthrough (structure, not wording to reuse):
- **Subject leads with the connection**: `<Connection> | <Your school + year> Interested in <Group> at <Firm>`.
- Body, about 90 words: greeting → who I am (name, year, school) → **the specific shared thing** → a small,
  specific ask (15–20 minute call about their experience in their group) → resume attached → sign-off.
- Resume attached automatically. **Schedule send**, not only send now.
- Editable email **templates** (outreach, thank-you, follow-up) that drafts start from.

## 8. Tracking
- Pipeline stages implied by the funnel: **lead → drafted → sent → replied → booked → completed**.
- Follow-ups are drafted automatically and surface as "ready to send".
- Meetings (coffee chats) are tracked with date/time.

## 9. Free tier vs Pro (what we could actually see)
- After a real resume upload, the free account showed **1 ranked person**, with a connection chip for a shared
  university. Profile, Pipeline and the rest open a **"Start Pro to continue"** paywall.
- Pro: $49.99/month (or $35.99/week, $112.49/3 months). 1,000 drafts a month, at most 250 in any 7 days,
  regenerations count as drafts.
- The other screens were only visible through the tour's sample data and the landing page.

---

## 10. What we take, and what we do differently

**Product ideas worth adopting (our own implementation):**
1. **Connection-first everything.** Ranking, the Connection column, chip tooltips, and the email subject/opening
   all lead with the shared thing.
2. **"What we read" panel.** Show the extracted facts and let the user edit them before matching (trust + accuracy).
3. **Background questions** beyond the CV: hometown/school, life outside work, plus what you're looking for.
4. **Table + Dossier views**, with multi-select and "Generate emails" in bulk.
5. **Drafts inbox** with an editable **template** that drafts start from.
6. **Dashboard funnel** with conversion rates, a "ready to send" queue and next actions (follow-ups due).
7. Async generation status when drafting many emails.

**Where ours differs (by brief or by design):**
| Mapped | Ours |
|---|---|
| Investment bankers, US | **Founders of Indian startups**, our own sourced database |
| Person-centric (banker at a firm) | Person **and company**: sector, stage, founded, HQ, what they build |
| Connection = school/club/employer | Same, plus **target sector fit** and **skills ↔ product** fit, each with its source |
| Email addresses presumably in-house | **Email finder + verification status** shown per founder (pattern, MX, site evidence) |
| Real sending + schedule | **Test mode enforced in code**: every send goes to the user's own inbox |
| Paid ($49.99/mo) | **₹0 to run**, no API keys, open data + open-source tools |
| Ask: coffee chat about their group | Ask: a short call about **internship/early-career roles** at their startup |
| Their visual design | Our own name, colours, layout and copy. Nothing copied. |

**Not adopting (for now):** schedule send, auto follow-ups, meetings calendar, quotas/paywall, photos/logos of
real people (we have no licence for them; we use initials avatars).

import { useEffect, useRef, useState, type DragEvent } from 'react'
import { api, type Answers, type Health, type Profile, type ProfileFact } from '../api'
import { authEnabled } from '../auth'
import '../landing.css'

/** Guided set-up: one question at a time, with a ledger of everything Overlap has read so far. */

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/
const STEPS = ['Your CV', 'What you want', 'About you', 'Check'] as const
const SECTORS = [
  ['ai', 'AI / applied AI'],
  ['devtools', 'Developer tools'],
  ['saas', 'B2B SaaS'],
  ['fintech', 'Fintech'],
] as const
const STAGES = [
  ['early', 'Early', 'pre-seed to Series A'],
  ['growth', 'Growth', 'Series B to C'],
  ['late', 'Late', 'Series D and later'],
] as const
const KIND_LABEL: Record<string, string> = {
  education: 'College',
  employer: 'Worked at',
  project: 'Project',
  skill: 'Skill',
  interest: 'Interest',
}
// An invented person, for reviewers and anyone who wants to see the flow before sharing their own CV.
const SAMPLE_CV = `Asha Verma
asha.verma@example.com | Bengaluru
Education
Indian Institute of Technology Delhi
B.Tech, Computer Science and Engineering, 2021 - 2025
Experience
Software Engineering Intern, Razorpay | May 2024 - Jul 2024
- Built an internal API for payout reconciliation in Go and PostgreSQL
Projects
DocChat - retrieval-augmented chatbot over PDFs
- LangChain, FAISS and an open LLM; answers cite the page they came from
Skills
Languages: Python, Go, TypeScript
Frameworks: FastAPI, React, Docker, PostgreSQL
Interests
Badminton, music, open source`

const EMPTY: Answers = { target_roles: [], target_sectors: [], stages: [], city: '', headline: '', interests: [] }
const list = (s: string) =>
  s
    .split(',')
    .map((x) => x.trim())
    .filter(Boolean)

export default function Start() {
  const [loaded, setLoaded] = useState<Profile | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [step, setStep] = useState(0)
  const [facts, setFacts] = useState<ProfileFact[]>([])
  const [answers, setAnswers] = useState<Answers>(EMPTY)
  const [roles, setRoles] = useState('')
  const [interests, setInterests] = useState('')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [note, setNote] = useState<{ text: string; tone: 'ok' | 'error' } | null>(null)
  const [busy, setBusy] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [pasting, setPasting] = useState(false)
  const [paste, setPaste] = useState('')
  const [adding, setAdding] = useState<{ kind: ProfileFact['kind']; value: string }>({ kind: 'skill', value: '' })
  const file = useRef<HTMLInputElement>(null)

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null))
    api
      .profile()
      .then((p) => {
        setLoaded(p)
        setName(p.name)
        setEmail(p.email)
        setAnswers({ ...EMPTY, ...p.answers })
        setRoles((p.answers.target_roles ?? []).join(', '))
        setInterests((p.answers.interests ?? []).join(', '))
        setFacts(p.facts.filter((f) => f.origin !== 'answer'))
      })
      .catch((e: Error) => setNote({ text: e.message, tone: 'error' }))
  }, [])

  const read = async (load: () => Promise<import('../api').Proposal>) => {
    setBusy(true)
    setNote(null)
    try {
      const p = await load()
      setFacts((current) => [...current.filter((f) => f.origin !== 'cv'), ...p.facts])
      // A new CV wins wherever it says something, so a sample profile, an earlier CV or browser autofill
      // doesn't linger. Anything the CV doesn't mention is left as it was.
      const s = p.suggested
      if (s?.name) setName(s.name)
      if (s?.email) setEmail(s.email)
      if (s?.city) setAnswers((a) => ({ ...a, city: s.city }))
      // Same limits the server checks: at most 15 interests of up to 120 characters each.
      const cvInterests = p.facts.filter((f) => f.kind === 'interest' && f.value.length <= 120).map((f) => f.value).slice(0, 15)
      if (cvInterests.length) setInterests(cvInterests.join(', '))
      setNote({ text: p.message, tone: p.facts.length ? 'ok' : 'error' })
      setPasting(false)
      if (p.facts.length) setStep(1)
    } catch (e) {
      setNote({ text: (e as Error).message, tone: 'error' })
    } finally {
      setBusy(false)
    }
  }
  const upload = (f: File | undefined) => f && read(() => api.uploadCv(f))
  const trySample = () => {
    setAnswers((a) => ({ ...a, target_sectors: ['ai', 'devtools'], stages: ['early'] }))
    if (!roles.trim()) setRoles('SDE internship, full-stack intern')
    read(() => api.pasteProfile(SAMPLE_CV))
  }
  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDragging(false)
    upload(e.dataTransfer.files?.[0])
  }

  const toggle = (field: 'target_sectors' | 'stages', value: string) =>
    setAnswers((a) => ({
      ...a,
      [field]: a[field].includes(value) ? a[field].filter((x) => x !== value) : [...a[field], value],
    }))

  const next = () => {
    setNote(null)
    if (step === 1 && !answers.target_sectors.length)
      return setNote({ text: 'Pick at least one sector, so founders can be ranked for what you want.', tone: 'error' })
    if (step === 2 && !name.trim()) return setNote({ text: 'Add your name. It signs your emails.', tone: 'error' })
    if (step === 2 && email && !EMAIL.test(email)) return setNote({ text: "That email doesn't look right.", tone: 'error' })
    setStep((s) => Math.min(s + 1, STEPS.length - 1))
  }

  const finish = async () => {
    setBusy(true)
    try {
      await api.saveProfile({
        name: name.trim(),
        email: email.trim(),
        answers: { ...answers, target_roles: list(roles), interests: list(interests) },
        facts: facts.filter((f) => f.origin !== 'answer'),
      })
      window.location.hash = 'discover'
    } catch (e) {
      setNote({ text: (e as Error).message, tone: 'error' })
      setBusy(false)
    }
  }

  const addFact = () => {
    if (!adding.value.trim()) return
    setFacts((f) => [...f, { kind: adding.kind, value: adding.value.trim(), origin: 'manual', excerpt: null }])
    setAdding({ ...adding, value: '' })
  }
  const remove = (i: number) => {
    const gone = facts[i]
    setFacts((f) => f.filter((_, j) => j !== i))
    // Interests also live in the "Outside work" answer, which is saved as facts: drop it there too, or it comes back.
    if (gone?.kind === 'interest') {
      const drop = gone.value.trim().toLowerCase()
      setInterests((v) => list(v).filter((x) => x.toLowerCase() !== drop).join(', '))
    }
  }

  const aiOn = health && health.llm !== 'off'
  const returning = loaded?.exists && loaded.facts.length > 0

  return (
    <div
      className={`ob ${dragging ? 'ob-dragging' : ''}`}
      onDragOver={(e) => {
        if (step !== 0) return
        e.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={step === 0 ? onDrop : undefined}
    >
      <header className="ob-head">
        <a href="#" className="st-logo" aria-label="Overlap home">
          <span className="lp-mark">◐</span> overlap
        </a>
        <ol className="ob-steps" aria-label="Set-up steps">
          {STEPS.map((label, i) => (
            <li key={label} className={i === step ? 'now' : i < step ? 'done' : ''} aria-current={i === step ? 'step' : undefined}>
              <button type="button" disabled={i > step} onClick={() => setStep(i)}>
                <span>{i < step ? '✓' : i + 1}</span> {label}
              </button>
            </li>
          ))}
        </ol>
        {returning ? (
          <a className="ob-skip" href="#discover">
            Go to your founders →
          </a>
        ) : (
          <span />
        )}
      </header>

      <main className={`ob-main ${step === 3 ? 'ob-main-wide' : ''}`}>
        <section className="ob-card" aria-live="polite">
          {step === 0 && (
            <>
              <h1>{returning ? `Welcome back${name ? `, ${name.split(' ')[0]}` : ''}.` : 'Start with your CV.'}</h1>
              <p className="ob-sub">
                Overlap reads it for your college, past companies, projects, skills and interests. You check every fact
                before it is used.
              </p>
              <button type="button" className="ob-drop" onClick={() => file.current?.click()} disabled={busy}>
                <span className="ob-drop-icon" aria-hidden>
                  ↥
                </span>
                <span>
                  <strong>{busy ? 'Reading your CV…' : 'Drop your CV here, or choose a file'}</strong>
                  <small>PDF, Word (.docx) or .txt, up to 5 MB</small>
                </span>
              </button>
              <input
                ref={file}
                type="file"
                hidden
                accept=".pdf,.docx,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain"
                onChange={(e) => upload(e.target.files?.[0])}
              />
              {pasting ? (
                <div className="ob-paste">
                  <textarea rows={7} value={paste} onChange={(e) => setPaste(e.target.value)} placeholder="Paste your CV or LinkedIn profile as text" />
                  <div className="ob-row">
                    <button type="button" className="ob-btn" disabled={busy || paste.trim().length < 20} onClick={() => read(() => api.pasteProfile(paste))}>
                      Read this text
                    </button>
                    <button type="button" className="ob-link" onClick={() => setPasting(false)}>
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <p className="ob-alt">
                  <button type="button" className="ob-link" onClick={() => setPasting(true)}>
                    Paste text instead
                  </button>
                  <span>·</span>
                  <button type="button" className="ob-link" onClick={() => setStep(1)}>
                    {returning ? 'Keep my saved facts' : 'No CV? Fill it in by hand'}
                  </button>
                  <span>·</span>
                  <button type="button" className="ob-link" disabled={busy} onClick={trySample}>
                    Try a sample profile
                  </button>
                </p>
              )}
              <ul className="ob-promises">
                <li>Nothing is ever emailed to a founder. Test sends go only to you.</li>
                <li>
                  {authEnabled
                    ? 'Your CV text is stored in your account only, and “Reset profile” deletes it.'
                    : 'Your CV text stays in the database on this computer, and “Reset profile” deletes it.'}
                  {aiOn && ' The text is also sent to the AI model shown in the sidebar, to read it.'}
                </li>
              </ul>
            </>
          )}

          {step === 1 && (
            <>
              <h1>What are you looking for?</h1>
              <p className="ob-sub">This decides career fit: which founders are worth your time, before anything you share.</p>
              <fieldset className="ob-q">
                <legend>Sectors you'd like to work in</legend>
                <div className="ob-options">
                  {SECTORS.map(([v, label]) => (
                    <button type="button" key={v} className={`ob-option ${answers.target_sectors.includes(v) ? 'on' : ''}`} aria-pressed={answers.target_sectors.includes(v)} onClick={() => toggle('target_sectors', v)}>
                      {label}
                    </button>
                  ))}
                </div>
              </fieldset>
              <fieldset className="ob-q">
                <legend>Company stage</legend>
                <div className="ob-options">
                  {STAGES.map(([v, label, hint]) => (
                    <button type="button" key={v} className={`ob-option ${answers.stages.includes(v) ? 'on' : ''}`} aria-pressed={answers.stages.includes(v)} onClick={() => toggle('stages', v)}>
                      {label}
                      <small>{hint}</small>
                    </button>
                  ))}
                </div>
              </fieldset>
              <div className="ob-q">
                <label htmlFor="ob-roles">Roles you want</label>
                <input id="ob-roles" aria-describedby="ob-roles-hint" value={roles} onChange={(e) => setRoles(e.target.value)} placeholder="SDE internship, full-stack intern" />
                <small id="ob-roles-hint">Separate with commas. The first one goes into your emails.</small>
              </div>
            </>
          )}

          {step === 2 && (
            <>
              <h1>A little about you.</h1>
              <p className="ob-sub">Shared ground beyond the CV: the city you live in and what you do outside work.</p>
              <div className="ob-grid">
                <label className="ob-q">
                  <span>Your name</span>
                  <input value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" maxLength={80} />
                </label>
                <label className="ob-q">
                  <span>
                    Email <em>optional, for your sign-off</em>
                  </span>
                  <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" maxLength={120} />
                </label>
                <label className="ob-q">
                  <span>City you live in</span>
                  <input value={answers.city} autoComplete="address-level2" onChange={(e) => setAnswers({ ...answers, city: e.target.value })} placeholder="Bengaluru" maxLength={60} />
                </label>
                <label className="ob-q">
                  <span>Outside work</span>
                  <input value={interests} onChange={(e) => setInterests(e.target.value)} placeholder="badminton, chess, open source" />
                </label>
              </div>
              <label className="ob-q">
                <span>
                  One line about you <em>optional, opens your emails</em>
                </span>
                <input value={answers.headline} onChange={(e) => setAnswers({ ...answers, headline: e.target.value })} placeholder="final-year CS student at IIT Delhi who builds with LLMs" maxLength={160} />
              </label>
            </>
          )}

          {step === 3 && (
            <>
              <h1>Is this right?</h1>
              <p className="ob-sub">
                Only these facts are used to rank founders and write your emails. Remove anything that's wrong; each one
                shows the line it came from.
              </p>
              <Ledger facts={facts} onRemove={remove} big />
              <div className="ob-add">
                <select value={adding.kind} onChange={(e) => setAdding({ ...adding, kind: e.target.value as ProfileFact['kind'] })} aria-label="Kind of fact">
                  {Object.entries(KIND_LABEL).map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
                <input value={adding.value} onChange={(e) => setAdding({ ...adding, value: e.target.value })} onKeyDown={(e) => e.key === 'Enter' && addFact()} placeholder="Add something we missed, e.g. IIT Bombay, Razorpay, Kubernetes" aria-label="Fact" />
                <button type="button" className="ob-link" onClick={addFact}>
                  Add
                </button>
              </div>
            </>
          )}

          {note && (
            <p className={`ob-note ${note.tone}`} role={note.tone === 'error' ? 'alert' : 'status'}>
              {note.text}
            </p>
          )}

          {step > 0 && (
            <div className="ob-nav">
              <button type="button" className="ob-link" onClick={() => setStep(step - 1)}>
                ← Back
              </button>
              {step < 3 ? (
                <button type="button" className="ob-btn" onClick={next}>
                  Continue
                </button>
              ) : (
                <button type="button" className="ob-btn" disabled={busy} onClick={finish}>
                  {busy ? 'Saving…' : `See founders ranked for you →`}
                </button>
              )}
            </div>
          )}
        </section>

        {step < 3 && (
          <aside className="ob-ledger" aria-label="What Overlap read">
            <h2>What Overlap read</h2>
            {facts.length === 0 && !answers.target_sectors.length ? (
              <p className="ob-empty">Your facts appear here as you go, each with the line it came from.</p>
            ) : (
              <>
                <Ledger facts={facts} onRemove={remove} />
                {(answers.target_sectors.length > 0 || answers.stages.length > 0) && (
                  <div className="ob-wants">
                    <span>Looking for</span>
                    <p>
                      {[
                        ...answers.target_sectors.map((s) => SECTORS.find(([v]) => v === s)?.[1]),
                        ...answers.stages.map((s) => `${STAGES.find(([v]) => v === s)?.[1]} stage`),
                      ].join(' · ')}
                    </p>
                  </div>
                )}
              </>
            )}
          </aside>
        )}
      </main>
    </div>
  )
}

function Ledger({ facts, onRemove, big = false }: { facts: ProfileFact[]; onRemove: (i: number) => void; big?: boolean }) {
  const order = ['education', 'employer', 'project']
  const indexed = facts.map((f, i) => ({ f, i }))
  const rows = indexed.filter(({ f }) => order.includes(f.kind)).sort((a, b) => order.indexOf(a.f.kind) - order.indexOf(b.f.kind))
  // Skills and interests are short and many: one row each, as removable chips.
  const groups = (['skill', 'interest'] as const)
    .map((kind) => ({ kind, items: indexed.filter(({ f }) => f.kind === kind) }))
    .filter((g) => g.items.length)
  if (!facts.length) return <p className="ob-empty">No facts yet. Add them below, or go back and upload a CV.</p>
  return (
    <ul className={`ob-facts ${big ? 'big' : ''}`}>
      {rows.map(({ f, i }) => (
        <li key={`${f.kind}-${f.value}-${i}`}>
          <span className="ob-kind">{KIND_LABEL[f.kind] ?? f.kind}</span>
          <span className="ob-val">
            {f.value}
            {f.excerpt && <small>“{f.excerpt.split(' · ')[0]}”</small>}
            {f.section === 'ai' && <em className="ob-ai">read by AI, quoted from your CV</em>}
          </span>
          <button type="button" className="ob-x" aria-label={`Remove ${f.value}`} onClick={() => onRemove(i)}>
            ×
          </button>
        </li>
      ))}
      {groups.map((g) => (
        <li key={g.kind} className="ob-group">
          <span className="ob-kind">{g.kind === 'skill' ? 'Skills' : 'Interests'}</span>
          <span className="ob-chips">
            {g.items.map(({ f, i }) => (
              <span key={`${f.value}-${i}`} className="ob-chip" title={f.excerpt ? `From: “${f.excerpt}”` : 'Added by you'}>
                {f.value}
                <button type="button" aria-label={`Remove ${f.value}`} onClick={() => onRemove(i)}>
                  ×
                </button>
              </span>
            ))}
          </span>
        </li>
      ))}
    </ul>
  )
}

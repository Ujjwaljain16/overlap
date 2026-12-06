import { useEffect, useState } from 'react'
import { api, type Answers, type ProfileFact, type Proposal } from '../api'
import type { Go } from '../App'
import { ErrorBox, Skeleton, useLoad, useToast } from '../ui'

const KINDS: { kind: ProfileFact['kind']; label: string }[] = [
  { kind: 'education', label: 'Education' },
  { kind: 'employer', label: 'Experience' },
  { kind: 'project', label: 'Projects' },
  { kind: 'skill', label: 'Skills' },
  { kind: 'interest', label: 'Interests' },
]
const SECTORS = [
  ['ai', 'AI / applied AI'],
  ['devtools', 'Developer tools'],
  ['saas', 'B2B SaaS'],
  ['fintech', 'Fintech'],
] as const
const STAGES = [
  ['early', 'Early (pre-seed to Series A)'],
  ['growth', 'Growth (Series B–C)'],
  ['late', 'Late'],
] as const
const EMPTY: Answers = { target_roles: [], target_sectors: [], stages: [], city: '', headline: '', interests: [] }

const split = (s: string) =>
  s
    .split(',')
    .map((x) => x.trim())
    .filter(Boolean)

export default function Background({ go }: { go: Go }) {
  const toast = useToast()
  const { data, error, loading, reload } = useLoad(() => api.profile(), [])
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [answers, setAnswers] = useState<Answers>(EMPTY)
  const [facts, setFacts] = useState<ProfileFact[]>([])
  const [proposal, setProposal] = useState<Proposal | null>(null)
  const [busy, setBusy] = useState(false)
  const [dirty, setDirty] = useState(false)
  const [paste, setPaste] = useState('')
  const [showPaste, setShowPaste] = useState(false)
  const [adding, setAdding] = useState<{ kind: ProfileFact['kind']; value: string }>({ kind: 'skill', value: '' })
  const [rolesText, setRolesText] = useState('')
  const [interestsText, setInterestsText] = useState('')

  useEffect(() => {
    if (!data) return
    setName(data.name)
    setEmail(data.email)
    setAnswers({ ...EMPTY, ...data.answers })
    setRolesText((data.answers.target_roles ?? []).join(', '))
    setInterestsText((data.answers.interests ?? []).join(', '))
    setFacts(data.facts.filter((f) => f.origin !== 'answer'))
    setDirty(false)
  }, [data])

  const touch = () => setDirty(true)

  const applyProposal = (p: Proposal) => {
    setProposal(p)
    setFacts((current) => [...current.filter((f) => f.origin !== 'cv'), ...p.facts])
    // A new CV wins wherever it says something: otherwise a sample profile, an earlier CV or the browser's
    // address autofill would stay in these boxes. Anything the CV doesn't mention is left as it was.
    const s = p.suggested
    if (s?.name) setName(s.name)
    if (s?.email) setEmail(s.email)
    if (s?.city) setAnswers((a) => ({ ...a, city: s.city }))
    // Same limits the server checks: at most 15 interests of up to 120 characters each.
    const cvInterests = p.facts.filter((f) => f.kind === 'interest' && f.value.length <= 120).map((f) => f.value).slice(0, 15)
    if (cvInterests.length) setInterestsText(cvInterests.join(', '))
    touch()
    toast(p.message, p.facts.length ? 'ok' : 'error')
  }

  const upload = async (file: File | undefined) => {
    if (!file) return
    setBusy(true)
    try {
      applyProposal(await api.uploadCv(file))
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setBusy(false)
    }
  }

  const readPaste = async () => {
    setBusy(true)
    try {
      applyProposal(await api.pasteProfile(paste))
      setShowPaste(false)
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setBusy(false)
    }
  }

  const save = async () => {
    setBusy(true)
    try {
      const a = { ...answers, target_roles: split(rolesText), interests: split(interestsText) }
      await api.saveProfile({ name, email, answers: a, facts: facts.filter((f) => f.origin !== 'answer') })
      toast('Saved. Your ranking is updated.')
      setProposal(null)
      reload()
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setBusy(false)
    }
  }

  const reset = async () => {
    if (!confirm('Delete your profile, CV text, drafts, test messages and outreach history? This cannot be undone.')) return
    await api.resetProfile()
    toast('Everything personal was deleted.')
    setProposal(null)
    reload()
  }

  const toggle = (field: 'target_sectors' | 'stages', value: string) => {
    setAnswers((a) => ({
      ...a,
      [field]: a[field].includes(value) ? a[field].filter((x) => x !== value) : [...a[field], value],
    }))
    touch()
  }

  const addFact = () => {
    if (!adding.value.trim()) return
    setFacts((f) => [...f, { kind: adding.kind, value: adding.value.trim(), origin: 'manual', excerpt: null }])
    setAdding({ ...adding, value: '' })
    touch()
  }

  if (loading && !data) return <Skeleton rows={6} />
  if (error) return <ErrorBox message={error} retry={reload} />

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Your background</h1>
          <p className="muted">
            Overlap reads your CV, you check what it understood, and only the facts you keep are used for matching and
            emails.
          </p>
        </div>
        <div className="actions">
          {data?.exists && (
            <button className="btn ghost danger" onClick={reset}>
              Reset profile
            </button>
          )}
          <button className="btn primary" disabled={busy || !dirty} onClick={save}>
            {dirty ? 'Save background' : 'Saved'}
          </button>
        </div>
      </header>

      <section className="card step">
        <h2>
          <span className="step-num">1</span> Add your CV
        </h2>
        <div className="row">
          <label className="btn">
            {busy ? 'Reading…' : data?.has_cv ? 'Upload a new CV' : 'Upload CV'}
            <input type="file" accept=".pdf,.docx,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain" className="visually-hidden" disabled={busy} onChange={(e) => upload(e.target.files?.[0])} />
          </label>
          <button className="btn ghost" onClick={() => setShowPaste((s) => !s)}>
            …or paste your profile as text
          </button>
          <span className="muted small">PDF, Word (.docx) or .txt, up to 5 MB. Saved only in your local database; if an AI model is switched on (see the sidebar), the text is also sent to it to read your CV.</span>
        </div>
        {showPaste && (
          <div className="paste">
            <textarea
              rows={8}
              value={paste}
              onChange={(e) => setPaste(e.target.value)}
              placeholder={'Paste your CV or profile text. Headings like Education, Experience, Projects, Skills and Interests help.'}
            />
            <button className="btn" disabled={busy || paste.trim().length < 20} onClick={readPaste}>
              Read this text
            </button>
          </div>
        )}
        {proposal && (
          <p className={proposal.scanned || !proposal.facts.length ? 'notice warn' : 'notice'}>
            {proposal.message}
            {proposal.sections_missing.length > 0 && !proposal.scanned && (
              <> Not found in your CV: {proposal.sections_missing.join(', ')}. The questions below cover them.</>
            )}
          </p>
        )}
      </section>

      <section className="card step">
        <h2>
          <span className="step-num">2</span> A few questions
        </h2>
        <div className="grid2">
          <label>
            Your name
            <input value={name} autoComplete="name" onChange={(e) => (setName(e.target.value), touch())} placeholder="Used to sign emails" />
          </label>
          <label>
            Your email
            <input value={email} type="email" autoComplete="email" onChange={(e) => (setEmail(e.target.value), touch())} placeholder="you@example.com" />
          </label>
          <label className="span2">
            One line about you
            <input
              value={answers.headline}
              maxLength={160}
              onChange={(e) => (setAnswers({ ...answers, headline: e.target.value }), touch())}
              placeholder="e.g. final-year CS student at IIT Delhi who builds with LLMs"
            />
          </label>
          <label>
            Roles you want (comma separated)
            <input value={rolesText} onChange={(e) => (setRolesText(e.target.value), touch())} placeholder="SDE internship, full-stack intern" />
          </label>
          <label>
            Your city
            <input
              value={answers.city}
              autoComplete="address-level2"
              onChange={(e) => (setAnswers({ ...answers, city: e.target.value }), touch())}
              placeholder="Bengaluru"
            />
          </label>
          <label className="span2">
            Interests outside work (comma separated)
            <input value={interestsText} onChange={(e) => (setInterestsText(e.target.value), touch())} placeholder="badminton, travel, open source" />
          </label>
        </div>
        <div className="choice-group">
          <span>Sectors you're excited about</span>
          {SECTORS.map(([v, l]) => (
            <button key={v} className={`pill ${answers.target_sectors.includes(v) ? 'on' : ''}`} onClick={() => toggle('target_sectors', v)}>
              {l}
            </button>
          ))}
        </div>
        <div className="choice-group">
          <span>Company stage</span>
          {STAGES.map(([v, l]) => (
            <button key={v} className={`pill ${answers.stages.includes(v) ? 'on' : ''}`} onClick={() => toggle('stages', v)}>
              {l}
            </button>
          ))}
        </div>
      </section>

      <section className="card step">
        <h2>
          <span className="step-num">3</span> What we understood
        </h2>
        <p className="muted small">Each fact shows the line it came from. Remove anything wrong; edit by removing and re-adding.</p>
        {facts.length === 0 && <p className="muted">No facts yet. Upload a CV or add them below.</p>}
        {KINDS.map(({ kind, label }) => {
          const list = facts.map((f, i) => ({ f, i })).filter(({ f }) => f.kind === kind)
          if (!list.length) return null
          return (
            <div key={kind} className="fact-group">
              <h3>{label}</h3>
              <div className="chips">
                {list.map(({ f, i }) => (
                  <div key={i} className="chip" title={f.excerpt ?? 'Added by you'}>
                    <span>{f.value}</span>
                    <small>{f.origin === 'manual' ? 'added by you' : f.excerpt}</small>
                    <button
                      aria-label={`Remove ${f.value}`}
                      onClick={() => (setFacts((all) => all.filter((_, j) => j !== i)), touch())}
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )
        })}
        <div className="row add-fact">
          <select value={adding.kind} onChange={(e) => setAdding({ ...adding, kind: e.target.value as ProfileFact['kind'] })}>
            {KINDS.map((k) => (
              <option key={k.kind} value={k.kind}>
                {k.label}
              </option>
            ))}
          </select>
          <input
            value={adding.value}
            placeholder="e.g. IIT Bombay, Razorpay, a project name, Kubernetes"
            onChange={(e) => setAdding({ ...adding, value: e.target.value })}
            onKeyDown={(e) => e.key === 'Enter' && addFact()}
          />
          <button className="btn" onClick={addFact}>
            Add
          </button>
        </div>
      </section>

      <div className="page-foot">
        <button className="btn primary" disabled={busy || !dirty} onClick={save}>
          {dirty ? 'Save background' : 'Saved'}
        </button>
        {data?.exists && !dirty && (
          <button className="btn" onClick={() => go('discover')}>
            See your ranked founders →
          </button>
        )}
      </div>
    </div>
  )
}

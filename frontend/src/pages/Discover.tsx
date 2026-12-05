import { useEffect, useState } from 'react'
import { api, ApiError, STATUS_LABEL, type Fact, type PersonRow } from '../api'
import type { Go } from '../App'
import { Avatar, Empty, ErrorBox, ScoreBar, SignalList, Skeleton, SourceLinks, useLoad, useToast } from '../ui'

const FACT_LABEL: Record<string, string> = {
  identity: 'Role',
  education: 'Education',
  degree: 'Degree',
  employer: 'Worked at',
  previous_venture: 'Previous venture',
  background: 'Background',
  interest: 'Interest',
  community: 'Community',
  city: 'Lives in',
  product: 'Product',
  sector: 'Sector',
  domain: 'Focus',
  stage: 'Stage',
  hiring: 'Hiring',
  hiring_note: 'On hiring',
  careers: 'Careers page',
  talking_point: 'Recent',
  founded: 'Founded',
  open_source: 'Open source',
  remote: 'Remote',
}

function FactTable({ facts, skip = [] }: { facts: Fact[]; skip?: string[] }) {
  const shown = facts.filter((f) => !skip.includes(f.kind))
  if (!shown.length) return <p className="muted small">Nothing recorded. Unknown, not absent.</p>
  return (
    <table className="facts">
      <tbody>
        {shown.map((f) => (
          <tr key={`${f.kind}-${f.id}`}>
            <th>{FACT_LABEL[f.kind] ?? f.kind}</th>
            <td>
              {f.value}
              {f.detail && <span className="muted"> · {f.detail}</span>}
            </td>
            <td>
              <SourceLinks sources={f.sources} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function DossierPanel({ id, alpha, go, onChange }: { id: number; alpha: number; go: Go; onChange: () => void }) {
  const toast = useToast()
  const { data: d, error, loading, reload } = useLoad(() => api.dossier(id, alpha), [id, alpha])
  const [busy, setBusy] = useState(false)

  const draft = async (angleId: string) => {
    setBusy(true)
    try {
      const created = await api.createDraft(id, angleId)
      toast('Draft created')
      onChange()
      go('messages', created.id)
    } catch (e) {
      if (e instanceof ApiError && e.status === 409 && d?.draft_id) go('messages', d.draft_id)
      else toast((e as Error).message, 'error')
    } finally {
      setBusy(false)
    }
  }

  if (loading && !d) return <Skeleton rows={8} />
  if (error || !d) return <ErrorBox message={error ?? 'Not found'} retry={reload} />
  const s = d.score
  return (
    <article className="dossier">
      <header className="dossier-head">
        <Avatar name={d.name} />
        <div>
          <h2>{d.name}</h2>
          <p>
            {d.role} at{' '}
            <a href={d.company.website} target="_blank" rel="noreferrer noopener">
              {d.company.name}
            </a>
          </p>
        </div>
        <button className="btn ghost close" onClick={() => go('discover')} aria-label="Close dossier">
          ×
        </button>
      </header>
      <div className="score-row">
        <div>
          <small>Career fit</small>
          <ScoreBar value={s.career_fit} label="Career fit" />
        </div>
        <div>
          <small>Shared background</small>
          <ScoreBar value={s.shared_background} label="Shared background" />
        </div>
        <div>
          <small>Evidence</small>
          <span>
            {s.known_signals}/{s.total_signals} signals known · {d.evidence_count} sources
          </span>
        </div>
      </div>

      <section>
        <h3>Angles for your email</h3>
        {d.angles.map((a) => (
          <div key={a.id} className={`angle ${a.kind}`}>
            <div>
              <strong>{a.label}</strong>
              {a.user_evidence?.excerpt && <span className="excerpt">You: “{a.user_evidence.excerpt}”</span>}
              {a.founder_evidence && <SourceLinks sources={a.founder_evidence.sources} />}
            </div>
            {d.draft_id ? (
              <button className="btn small" onClick={() => go('messages', d.draft_id!)}>
                Open draft
              </button>
            ) : (
              <button className="btn small primary" disabled={busy} onClick={() => draft(a.id)}>
                Draft with this angle
              </button>
            )}
          </div>
        ))}
      </section>

      <section>
        <h3>Why this person?</h3>
        <h4>Career fit</h4>
        <SignalList signals={s.career} />
        <h4>Shared background</h4>
        <SignalList signals={s.shared} />
      </section>

      <section>
        <h3>Background</h3>
        <FactTable facts={d.facts} skip={['identity']} />
      </section>
      <section>
        <h3>{d.company.name}</h3>
        <p className="muted small">Why it's in the database: {d.company.why_selected}</p>
        <FactTable facts={d.company.facts} />
      </section>
      <section>
        <h3>Email</h3>
        <p className="muted small">
          {d.email.label === 'not_researched' ? (
            "Email discovery hasn't been run for this founder."
          ) : (
            <>
              <strong>{EMAIL_LABEL[d.email.label]?.[0] ?? d.email.label}</strong>
              {d.email.redacted && <> · {d.email.redacted}</>}. {EMAIL_LABEL[d.email.label]?.[1]}
            </>
          )}{' '}
          Overlap never emails founders; drafts go only to your own test inbox.
        </p>
      </section>
      {d.outreach && (
        <section>
          <h3>Outreach</h3>
          <p>
            {STATUS_LABEL[d.outreach.status]} {d.outreach.notes && <span className="muted">· {d.outreach.notes}</span>}
          </p>
        </section>
      )}
    </article>
  )
}

const EMAIL_LABEL: Record<string, [string, string]> = {
  published: ['Published', "Their own address is on an official company page. That doesn't prove they still read it."],
  pattern_supported: ['Pattern supported', "A co-founder's published address shows the naming convention; this mailbox itself isn't confirmed."],
  domain_ok: ['Domain OK, mailbox unknown', 'The domain receives mail, but this address is a guess from common conventions.'],
  no_mail_routing: ['No mail routing', 'The company domain has no mail (MX) records.'],
  unknown: ['Unknown', "We couldn't check the domain."],
}

export default function Discover({ go, openId }: { go: Go; openId: number | null }) {
  const toast = useToast()
  const [alpha, setAlpha] = useState<number | null>(null)
  const [sliding, setSliding] = useState(0.6)
  const [sector, setSector] = useState('')
  const [stage, setStage] = useState('')
  const [q, setQ] = useState('')
  const [notContacted, setNotContacted] = useState(false)
  const [selected, setSelected] = useState<Set<number>>(new Set())

  useEffect(() => {
    api
      .settings()
      .then((s) => {
        setAlpha(s.alpha)
        setSliding(s.alpha)
      })
      .catch(() => setAlpha(0.6))
  }, [])

  const params: Record<string, string> = {}
  if (alpha !== null) params.alpha = String(alpha)
  if (sector) params.sector = sector
  if (stage) params.stage = stage
  if (q) params.q = q
  if (notContacted) params.contacted = 'false'
  const { data, error, loading, reload } = useLoad(
    () => (alpha === null ? new Promise<never>(() => {}) : api.people(params)),
    [alpha, sector, stage, q, notContacted],
  )

  const commitAlpha = (v: number) => {
    setAlpha(v)
    api.saveSettings(v).catch(() => {})
  }

  const bulk = async () => {
    try {
      const r = await api.bulkDrafts([...selected])
      toast(`${r.created.length} drafts created${r.skipped.length ? `, ${r.skipped.length} skipped (already drafted)` : ''}`)
      setSelected(new Set())
      reload()
    } catch (e) {
      toast((e as Error).message, 'error')
    }
  }

  const people: PersonRow[] = data?.people ?? []
  const toggle = (id: number) =>
    setSelected((s) => {
      const n = new Set(s)
      if (n.has(id)) n.delete(id)
      else n.add(id)
      return n
    })

  return (
    <div className={`page discover ${openId ? 'split' : ''}`}>
      <div className="list-pane">
        <header className="page-head">
          <div>
            <h1>{data ? `${people.length} founders ranked for you` : 'Founders ranked for you'}</h1>
            {data && data.profile_facts === 0 && (
              <p className="notice warn">
                You haven't added a background yet, so only company signals count.{' '}
                <a href="#background">Add your CV →</a>
              </p>
            )}
          </div>
          {selected.size > 0 && (
            <button className="btn primary" onClick={bulk}>
              Draft emails for {selected.size} selected
            </button>
          )}
        </header>
        <div className="toolbar">
          <label className="slider">
            <span>Prioritise</span>
            <small>career fit</small>
            <input
              type="range"
              min={0}
              max={1}
              step={0.1}
              value={1 - sliding}
              aria-label="Balance between career fit and shared background"
              onChange={(e) => setSliding(1 - Number(e.target.value))}
              onPointerUp={() => commitAlpha(sliding)}
              onKeyUp={() => commitAlpha(sliding)}
            />
            <small>shared background</small>
          </label>
          <select value={sector} onChange={(e) => setSector(e.target.value)} aria-label="Sector">
            <option value="">All sectors</option>
            <option value="ai">AI</option>
            <option value="devtools">Devtools</option>
            <option value="saas">SaaS</option>
            <option value="fintech">Fintech</option>
          </select>
          <select value={stage} onChange={(e) => setStage(e.target.value)} aria-label="Stage">
            <option value="">Any stage</option>
            <option value="early">Early</option>
            <option value="growth">Growth</option>
          </select>
          <label className="check">
            <input type="checkbox" checked={notContacted} onChange={(e) => setNotContacted(e.target.checked)} /> Not contacted
          </label>
          <input className="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name or company" />
        </div>

        {error && <ErrorBox message={error} retry={reload} />}
        {loading && !data && <Skeleton rows={8} />}
        {data && people.length === 0 && (
          <Empty title="No founders match these filters">
            <p>Clear a filter or search term to see more.</p>
          </Empty>
        )}
        {people.length > 0 && (
          <table className="people">
            <thead>
              <tr>
                <th aria-label="Select" />
                <th>#</th>
                <th>Founder</th>
                {!openId && <th>Company</th>}
                {!openId && <th>Background</th>}
                <th>Career fit</th>
                <th>Shared</th>
                {!openId && <th>Top reason</th>}
              </tr>
            </thead>
            <tbody>
              {people.map((p, i) => (
                <tr
                  key={p.id}
                  className={`${openId === p.id ? 'active' : ''} ${p.below_floor && !people[i - 1]?.below_floor && i > 0 ? 'floor' : ''}`}
                  onClick={() => go('discover', p.id)}
                >
                  <td onClick={(e) => e.stopPropagation()}>
                    <input type="checkbox" checked={selected.has(p.id)} onChange={() => toggle(p.id)} aria-label={`Select ${p.name}`} />
                  </td>
                  <td className="muted">{p.rank}</td>
                  <td>
                    <div className="who">
                      <Avatar name={p.name} />
                      <div>
                        <strong>{p.name}</strong>
                        <small>{openId ? `${p.company.name} · ${p.role}` : p.role}</small>
                        {p.status && <span className="badge tiny">{STATUS_LABEL[p.status]}</span>}
                      </div>
                    </div>
                  </td>
                  {!openId && (
                    <td>
                      {p.company.name}
                      <small className="muted block">
                        {p.sectors.join(', ')}
                        {p.stage ? ` · ${p.stage}` : ''}
                      </small>
                    </td>
                  )}
                  {!openId && <td className="small">{[...p.education, ...p.employers].slice(0, 3).join(', ') || <span className="muted">unknown</span>}</td>}
                  <td>
                    <ScoreBar value={p.career_fit} label="Career fit" />
                  </td>
                  <td>
                    <ScoreBar value={p.shared_background} label="Shared background" />
                  </td>
                  {!openId && (
                    <td className="reason">
                      {p.top_reason}
                      <small className="muted block">
                        {p.known_signals}/{p.total_signals} signals known · {p.evidence_count} sources
                      </small>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {people.some((p) => p.below_floor) && (
          <p className="muted small">
            Founders whose companies have a career fit under 20 are listed after the rest. Slide towards shared background to mix
            them in.
          </p>
        )}
      </div>
      {openId && alpha !== null && (
        <div className="detail-pane">
          <DossierPanel id={openId} alpha={alpha} go={go} onChange={reload} />
        </div>
      )}
    </div>
  )
}

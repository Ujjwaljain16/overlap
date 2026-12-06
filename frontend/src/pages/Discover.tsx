import { useEffect, useState } from 'react'
import { api, ApiError, STATUS_LABEL, type Connection, type Fact, type PersonRow } from '../api'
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
              {f.kind === 'sector' ? SECTOR(f.value) : f.value}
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

function Chips({ items, max }: { items: Connection[]; max?: number }) {
  if (!items.length) return <span className="muted small">No overlap found yet</span>
  const shown = max ? items.slice(0, max) : items
  return (
    <span className="conns">
      {shown.map((c) => (
        <span key={c.key} className={`conn ${c.kind}`} title={c.reason}>
          {c.label}
        </span>
      ))}
      {items.length > shown.length && <span className="conn more">+{items.length - shown.length}</span>}
    </span>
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
      <div className="dossier-chips">
        <Chips items={d.connections} />
      </div>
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
            {s.known_signals}/{s.total_signals} signals known · {d.evidence_count} {d.evidence_count === 1 ? 'source' : 'sources'}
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

      <details className="why">
        <summary>Why this rank?</summary>
        <h4>Career fit</h4>
        <SignalList signals={s.career} />
        <h4>Shared background</h4>
        <SignalList signals={s.shared} />
      </details>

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
              <EmailSource summary={d.email.summary} />
              {d.email.summary.identity === 'name_beside' && <> Their full name appears right next to the address there.</>}
              {d.email.summary.identity === 'named_founder' && <> The text there calls them a founder by first name.</>}
              {d.email.summary.identity === 'convention_only' && <> Matched to them by naming convention; their full name isn't next to it.</>}
              {typeof d.email.summary.convention_hint === 'string' && (
                <> Staff addresses at this domain use the <code>{d.email.summary.convention_hint}</code> convention, so that guess is listed first.</>
              )}
              {typeof d.email.summary.shared_inbox === 'string' && (
                <> The company also has a shared founders' inbox ({d.email.summary.shared_inbox}).</>
              )}
            </>
          )}{' '}
          Overlap never emails founders; drafts go only to your own test inbox.
        </p>
        <p className="small">
          <strong>Best route:</strong> {bestRoute(d.email.label, d.email.summary)}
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
  published: ['Published', "Their own address is on an official company page or in the company's own DNS records. That doesn't prove they still read it."],
  registered: ['Registered', "A Gravatar account exists for this exact address, so the mailbox is real. The owner could still be a namesake."],
  pattern_supported: ['Pattern supported', "A co-founder's published address shows the naming convention; this mailbox itself isn't confirmed."],
  domain_ok: ['Domain OK, mailbox unknown', 'The domain receives mail, but this address is a guess from common conventions.'],
  no_mail_routing: ['No mail routing', 'The company domain has no mail (MX) records.'],
  unknown: ['Unknown', "We couldn't check the domain."],
}

function EmailSource({ summary }: { summary: Record<string, unknown> }) {
  const src = summary.source as { url?: string; kind?: string; posted?: string } | null | undefined
  const url = src?.url
  if (!url) return null
  let text: string
  let href: string | null = null
  if (url.startsWith('dns:_dmarc')) text = "the company's DMARC DNS record (where it gets mail reports)"
  else if (url.startsWith('dns:')) text = "the company's DNS zone contact (SOA record)"
  else if (url.startsWith('gravatar:')) text = 'Gravatar (an account is registered to this exact address)'
  else if (src?.kind === 'hn') [text, href] = [`a Hacker News post (${src.posted})`, url]
  else if (src?.kind === 'wayback') [text, href] = [`an archived copy of the company's own page (${src.posted})`, url]
  else [text, href] = [url, url]
  return (
    <>
      {' '}Found in: {href ? <a href={href} target="_blank" rel="noreferrer">{text}</a> : text}.
    </>
  )
}

/** One-line recommendation for how to reach this founder, from the strongest evidence we have. */
function bestRoute(label: string, summary: Record<string, unknown>): string {
  const posted = (summary.source as { posted?: string } | null | undefined)?.posted
  const year = posted ? Number(posted.slice(0, 4)) : null
  const stale = year !== null && new Date().getFullYear() - year >= 3
  const shared = typeof summary.shared_inbox === 'string' ? summary.shared_inbox : null
  switch (label) {
    case 'published':
      return stale
        ? `Their own address, but the evidence is from ${year}. Send it, and if it bounces use ${shared ?? 'a warm intro or LinkedIn'}.`
        : 'Email their published address directly. It is the strongest evidence we have.'
    case 'registered':
      return 'Email the registered address. The mailbox exists; one short line on why you are writing helps if it is a namesake.'
    case 'pattern_supported':
      return "Email the first guess; a co-founder's real address shows the convention."
    case 'domain_ok':
      return shared
        ? `Write to the shared founders' inbox (${shared}); a guess at a personal address may bounce.`
        : 'The personal address is a guess. Send to the first guess and watch for a bounce, or ask for a warm intro.'
    case 'no_mail_routing':
      return 'The domain takes no mail. Use LinkedIn, X or a warm intro.'
    default:
      return 'Run email discovery first.'
  }
}

const PAGE = 25
const SECTOR_NAMES: Record<string, string> = { ai: 'AI', devtools: 'Developer tools', saas: 'B2B SaaS', fintech: 'Fintech' }
const SECTOR = (s: string) => SECTOR_NAMES[s] ?? s

export default function Discover({ go, openId }: { go: Go; openId: number | null }) {
  const toast = useToast()
  const [alpha, setAlpha] = useState<number | null>(null)
  const [sliding, setSliding] = useState(0.6)
  const [sector, setSector] = useState('')
  const [stage, setStage] = useState('')
  const [q, setQ] = useState('')
  const [notContacted, setNotContacted] = useState(false)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [paging, setPaging] = useState({ key: '', n: PAGE })
  const [drafting, setDrafting] = useState(false)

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
  const filterKey = `${sector}|${stage}|${q}|${notContacted}`
  const shown = paging.key === filterKey ? paging.n : PAGE

  const commitAlpha = (v: number) => {
    setAlpha(v)
    api.saveSettings(v).catch(() => {})
  }

  const bulk = async (ids: number[], thenOpen = false) => {
    setDrafting(true)
    try {
      const r = await api.bulkDrafts(ids)
      toast(`${r.created.length} drafts created${r.skipped.length ? `, ${r.skipped.length} skipped (already drafted)` : ''}`)
      setSelected(new Set())
      if (thenOpen) go('messages')
      else reload()
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setDrafting(false)
    }
  }

  const people: PersonRow[] = data?.people ?? []
  // One founder per company: three cold emails to co-founders of the same startup on the same day reads as spam.
  // Companies where you've already drafted for or contacted someone are skipped too.
  const touched = new Set(people.filter((p) => p.status || p.draft_id).map((p) => p.company.slug))
  const next: PersonRow[] = []
  for (const p of people) {
    if (next.length === 10) break
    if (p.below_floor || touched.has(p.company.slug)) continue
    touched.add(p.company.slug)
    next.push(p)
  }
  const visible = people.slice(0, shown)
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
        </header>
        {next.length > 0 && !openId && !q && (
          <section className="next-up" aria-label="Your next founders to contact">
            <div>
              <h2>Your next {next.length}</h2>
              <p className="muted small">The highest-ranked founders you haven't written to yet, one per company. One draft each, built from your strongest shared angle.</p>
            </div>
            <ol>
              {next.map((p) => (
                <li key={p.id}>
                  <button className="linklike" onClick={() => go('discover', p.id)}>
                    {p.name.split(' ')[0]} <span className="muted">· {p.company.name}</span>
                  </button>
                </li>
              ))}
            </ol>
            <button className="btn primary" disabled={drafting} onClick={() => bulk(next.map((p) => p.id), true)}>
              {drafting ? 'Drafting…' : `Draft all ${next.length}`}
            </button>
          </section>
        )}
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
            <option value="devtools">Developer tools</option>
            <option value="saas">B2B SaaS</option>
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
                {!openId && <th className="wide">Company</th>}
                {!openId && <th>What connects you</th>}
                <th className="wide">Career fit</th>
                <th className="wide">Shared</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((p, i) => (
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
                        {!openId && <small className="narrow-only">{p.company.name}</small>}
                        {p.status && <span className="badge tiny">{STATUS_LABEL[p.status]}</span>}
                      </div>
                    </div>
                  </td>
                  {!openId && (
                    <td className="wide">
                      {p.company.name}
                      <small className="muted block">
                        {p.sectors.map(SECTOR).join(', ')}
                        {p.stage ? ` · ${p.stage}` : ''}
                      </small>
                    </td>
                  )}
                  {!openId && (
                    <td className="reason">
                      <Chips items={p.connections} max={4} />
                      <small className="muted block">
                        {p.known_signals}/{p.total_signals} signals known · {p.evidence_count} {p.evidence_count === 1 ? 'source' : 'sources'}
                      </small>
                    </td>
                  )}
                  <td className="wide">
                    <ScoreBar value={p.career_fit} label="Career fit" />
                  </td>
                  <td className="wide">
                    <ScoreBar value={p.shared_background} label="Shared background" />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {people.length > shown && (
          <div className="more-row">
            <button className="btn" onClick={() => setPaging({ key: filterKey, n: shown + PAGE })}>
              Show {Math.min(PAGE, people.length - shown)} more
            </button>
            <span className="muted small">
              Showing {shown} of {people.length}
            </span>
          </div>
        )}
        {people.some((p) => p.below_floor) && (
          <p className="muted small">
            Founders whose companies have a career fit under 20 are listed after the rest. Slide towards shared background to mix
            them in.
          </p>
        )}
      </div>
      {selected.size > 0 && (
        <div className="selection-bar" role="region" aria-label="Selection">
          <span>
            <strong>{selected.size}</strong> selected
          </span>
          <button className="btn ghost" onClick={() => setSelected(new Set())}>
            Clear
          </button>
          <button className="btn primary" disabled={drafting} onClick={() => bulk([...selected])}>
            {drafting ? 'Drafting…' : `Draft ${selected.size} ${selected.size === 1 ? 'email' : 'emails'}`}
          </button>
        </div>
      )}
      {openId && alpha !== null && (
        <div className="detail-pane">
          <DossierPanel id={openId} alpha={alpha} go={go} onChange={reload} />
        </div>
      )}
    </div>
  )
}

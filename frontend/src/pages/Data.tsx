import { useState } from 'react'
import { api } from '../api'
import { ErrorBox, Skeleton, SourceLinks, useLoad } from '../ui'

function Stat({ label, value, of }: { label: string; value: number; of?: number }) {
  return (
    <div className="stat">
      <span className="stat-num">
        {value}
        {of !== undefined && <small>/{of}</small>}
      </span>
      <span className="muted small">{label}</span>
    </div>
  )
}

const SECTOR_NAME: Record<string, string> = { ai: 'AI', devtools: 'Developer tools', saas: 'B2B SaaS', fintech: 'Fintech' }
const LEVEL_ORDER = ['published', 'registered', 'pattern_supported', 'domain_ok', 'no_mail_routing', 'unknown']
const LEVEL_NAME: Record<string, string> = {
  published: 'published',
  registered: 'registered (Gravatar)',
  pattern_supported: 'pattern supported',
  domain_ok: 'domain OK (mailbox unknown)',
  no_mail_routing: 'no mail routing',
  unknown: 'unknown',
}

export default function Data() {
  const cov = useLoad(() => api.coverage(), [])
  const companies = useLoad(() => api.companies(), [])
  const [open, setOpen] = useState<string | null>(null)

  if (cov.error) return <ErrorBox message={cov.error} retry={cov.reload} />
  if (!cov.data) return <Skeleton rows={6} />
  const c = cov.data
  const all = c.companies
  const f = c.founders

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>The startup database</h1>
          <p className="muted">
            10 companies researched by hand from their own pages; 80 imported from open accelerator, YC and funding datasets.
            Every fact links to where it can be checked, with the date it was retrieved. Anything not listed is unknown.
          </p>
        </div>
      </header>
      <div className="stats">
        <Stat label="startups" value={all} />
        <Stat label="founders" value={f} />
        <Stat label="sourced facts" value={c.facts} />
        <Stat label="sources" value={c.sources} />
        <Stat label="founders with education" value={c.founders_with.education} of={f} />
        <Stat label="founders with a past employer" value={c.founders_with.employer} of={f} />
        <Stat label="founders with enough to personalise" value={c.founders_with.minimum_useful} of={f} />
        <Stat label="companies with stage" value={c.companies_with.stage} of={all} />
        <Stat label="companies with a hiring signal" value={c.companies_with.hiring} of={all} />
      </div>
      <p className="muted small">
        Sectors: {Object.entries(c.sectors).map(([k, v]) => `${SECTOR_NAME[k] ?? k} ${v}`).join(' · ')} — Sources:{' '}
        {Object.entries(c.sources_by_kind).map(([k, v]) => `${k.replace('_', ' ')} ${v}`).join(' · ')}
      </p>

      <section className="card">
        <h2>Email discovery</h2>
        {c.email_discovery.researched === 0 ? (
          <p className="muted">Not run yet. No founder addresses are stored, and drafts only ever go to your own test inbox.</p>
        ) : (
          <p>
            {c.email_discovery.researched} founders researched:{' '}
            {LEVEL_ORDER.filter((k) => c.email_discovery.by_label[k])
              .map((k) => `${LEVEL_NAME[k]} ${c.email_discovery.by_label[k]}`)
              .join(' · ')}
          </p>
        )}
      </section>

      {companies.error && <ErrorBox message={companies.error} retry={companies.reload} />}
      {!companies.data && !companies.error && <Skeleton rows={6} />}
      {companies.data && (
        <table className="companies">
          <thead>
            <tr>
              <th>Startup</th>
              <th>Why it's here</th>
              <th>Founders</th>
              <th>Facts</th>
            </tr>
          </thead>
          <tbody>
            {companies.data.map((co) => {
              const sectors = co.facts.filter((x) => x.kind === 'sector').map((x) => x.value)
              const nFacts = co.facts.length + co.people.reduce((n, p) => n + p.facts.length, 0)
              return (
                <tr key={co.slug} onClick={() => setOpen(open === co.slug ? null : co.slug)} className="clickable">
                  <td>
                    <a href={co.website} target="_blank" rel="noreferrer noopener" onClick={(e) => e.stopPropagation()}>
                      {co.name}
                    </a>
                    <small className="muted block">{sectors.map((x) => SECTOR_NAME[x] ?? x).join(', ')}</small>
                  </td>
                  <td className="small">
                    {co.why_selected}
                    {open === co.slug && (
                      <ul className="plain fact-list">
                        {[...co.facts.map((x) => ({ who: co.name, x })), ...co.people.flatMap((p) => p.facts.map((x) => ({ who: p.name, x })))].map(
                          ({ who, x }, i) => (
                            <li key={i}>
                              <span className="muted">{who}</span> · {x.kind}: {x.value} <SourceLinks sources={x.sources} />{' '}
                              <span className="muted">retrieved {x.sources[0]?.retrieved_at}</span>
                            </li>
                          ),
                        )}
                      </ul>
                    )}
                  </td>
                  <td className="small">{co.people.map((p) => p.name).join(', ')}</td>
                  <td className="muted">{open === co.slug ? 'hide' : `${nFacts} ▸`}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
    </div>
  )
}

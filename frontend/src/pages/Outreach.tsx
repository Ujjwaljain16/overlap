import { useState } from 'react'
import { api, STATUS_LABEL, type OutreachRow } from '../api'
import type { Go } from '../App'
import { Avatar, Empty, ErrorBox, Skeleton, useLoad, useToast } from '../ui'

const FUNNEL = [
  ['drafted', 'Drafted'],
  ['sent', 'Sent'],
  ['replied', 'Replied'],
  ['call_booked', 'Call booked'],
] as const

function Timeline({ pid }: { pid: number }) {
  const { data, error, loading } = useLoad(() => api.events(pid), [pid])
  if (loading) return <Skeleton rows={2} />
  if (error) return <ErrorBox message={error} />
  return (
    <ol className="timeline">
      {data?.map((e, i) => (
        <li key={i}>
          <span className="muted small">{new Date(e.at).toLocaleString()}</span> {e.kind.replace('_', ' ')}
          {e.detail && <span className="muted"> · {e.kind === 'status' ? STATUS_LABEL[e.detail] ?? e.detail : e.detail}</span>}
        </li>
      ))}
    </ol>
  )
}

function Row({ r, next, onChange }: { r: OutreachRow; next: string[]; onChange: () => void }) {
  const toast = useToast()
  const [notes, setNotes] = useState(r.notes)
  const [open, setOpen] = useState(false)

  const move = async (to: string) => {
    try {
      await api.setStatus(r.person_id, to)
      toast(`${r.name}: ${STATUS_LABEL[to]}`)
      onChange()
    } catch (e) {
      toast((e as Error).message, 'error')
    }
  }
  const patch = async (p: { notes?: string; follow_up_on?: string | null }) => {
    try {
      await api.editOutreach(r.person_id, p)
      onChange()
    } catch (e) {
      toast((e as Error).message, 'error')
    }
  }

  return (
    <>
      <tr>
        <td>
          <div className="who">
            <Avatar name={r.name} />
            <div>
              <strong>{r.name}</strong>
              <small>{r.company}</small>
            </div>
          </div>
        </td>
        <td>
          <span className={`badge status-${r.status}`}>{STATUS_LABEL[r.status]}</span>
        </td>
        <td>
          <select value="" onChange={(e) => e.target.value && move(e.target.value)} disabled={!next.length} aria-label={`Move ${r.name} to`}>
            <option value="">{next.length ? 'Move to…' : 'Final'}</option>
            {next.map((n) => (
              <option key={n} value={n}>
                {STATUS_LABEL[n]}
              </option>
            ))}
          </select>
        </td>
        <td>
          <input
            type="date"
            value={r.follow_up_on ?? ''}
            onChange={(e) => patch({ follow_up_on: e.target.value || null })}
            aria-label={`Follow-up date for ${r.name}`}
          />
        </td>
        <td>
          <input
            value={notes}
            placeholder="Notes"
            maxLength={2000}
            onChange={(e) => setNotes(e.target.value)}
            onBlur={() => notes !== r.notes && patch({ notes })}
          />
        </td>
        <td className="nowrap">
          {r.draft_id && (
            <a className="btn small ghost" href={`#messages/${r.draft_id}`}>
              Draft
            </a>
          )}
          <button className="btn small ghost" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
            Timeline
          </button>
        </td>
      </tr>
      {open && (
        <tr className="timeline-row">
          <td colSpan={6}>
            <Timeline pid={r.person_id} />
          </td>
        </tr>
      )}
    </>
  )
}

export default function Outreach({ go }: { go: Go }) {
  const { data, error, loading, reload } = useLoad(() => api.outreach(), [])
  const transitions = useLoad(() => api.transitions(), [])

  if (loading && !data) return <Skeleton rows={6} />
  if (error) return <ErrorBox message={error} retry={reload} />
  if (!data) return null
  const f = data.funnel
  const pct = (a: number, b: number) => (b ? `${Math.round((a / b) * 100)}%` : '–')

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Outreach</h1>
          <p className="muted">
            Track every conversation. <span className="badge">Simulated</span> In this build nothing is sent to founders, so “Sent”
            and “Replied” are statuses you set yourself.
          </p>
        </div>
      </header>
      <div className="funnel">
        {FUNNEL.map(([key, label], i) => (
          <div key={key} className="funnel-step">
            <span className="funnel-num">{f[key]}</span>
            <span>{label}</span>
            {i > 0 && f[FUNNEL[i - 1][0]] > 0 && <small className="muted">{pct(f[key], f[FUNNEL[i - 1][0]])} of {FUNNEL[i - 1][1].toLowerCase()}</small>}
          </div>
        ))}
      </div>

      {data.people.length > 0 && (() => {
        const due = data.follow_ups_due.length
        const unsent = data.people.filter((r) => r.status === 'drafted')
        const [text, action, to] =
          due > 0
            ? [`${due} follow-up${due === 1 ? ' is' : 's are'} due. A short, polite nudge is enough.`, 'See below', null]
            : unsent.length > 0
              ? [`${unsent.length} draft${unsent.length === 1 ? '' : 's'} waiting for review.`, 'Review drafts →', unsent[0].draft_id]
              : ['Everything drafted has been sent. Find the next founders to contact.', 'Discover →', null]
        return (
          <p className="next-action">
            <strong>Next:</strong> {text}{' '}
            {due === 0 && (
              <button className="btn small primary" onClick={() => (unsent.length ? go('messages', to) : go('discover'))}>
                {action}
              </button>
            )}
          </p>
        )
      })()}
      {data.follow_ups_due.length > 0 && (
        <section className="card">
          <h2>Follow-ups due</h2>
          <ul className="plain">
            {data.follow_ups_due.map((r) => (
              <li key={r.person_id}>
                <strong>{r.name}</strong> ({r.company}) · due {r.follow_up_on} · {STATUS_LABEL[r.status]}
                {r.status === 'sent' && <Nudge pid={r.person_id} />}
              </li>
            ))}
          </ul>
        </section>
      )}

      {data.people.length === 0 ? (
        <Empty title="Nothing in your pipeline yet">
          <p>Drafting an email adds the founder here.</p>
          <button className="btn" onClick={() => go('discover')}>
            Find founders →
          </button>
        </Empty>
      ) : (
        <table className="pipeline">
          <thead>
            <tr>
              <th>Founder</th>
              <th>Status</th>
              <th>Change</th>
              <th>Follow up</th>
              <th>Notes</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {data.people.map((r) => (
              <Row key={r.person_id} r={r} next={transitions.data?.[r.status] ?? []} onChange={reload} />
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}

/** Draft the follow-up on demand; the user copies it into their own mail client's thread. */
function Nudge({ pid }: { pid: number }) {
  const toast = useToast()
  const [text, setText] = useState<{ subject: string; body: string } | null>(null)
  if (!text)
    return (
      <>
        {' '}
        <button className="btn small" onClick={() => api.nudge(pid).then(setText, (e: Error) => toast(e.message, 'error'))}>
          Draft nudge
        </button>
      </>
    )
  return (
    <div className="nudge">
      <p className="small muted">Subject: {text.subject}</p>
      <pre className="nudge-body">{text.body}</pre>
      <button
        className="btn small"
        onClick={() => navigator.clipboard.writeText(text.body).then(() => toast('Nudge copied'), () => toast('Copy failed', 'error'))}
      >
        Copy
      </button>
    </div>
  )
}

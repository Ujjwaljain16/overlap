import { useEffect, useState } from 'react'
import { api, download, STATUS_LABEL, type Angle, type Draft } from '../api'
import type { Go } from '../App'
import { Avatar, Empty, ErrorBox, Skeleton, SourceLinks, newKey, useLoad, useToast } from '../ui'

type Nav = { pos: number; total: number; prev?: () => void; next?: () => void }

function Editor({ id, onChange, nav }: { id: number; onChange: () => void; nav: Nav }) {
  const toast = useToast()
  const { data: draft, error, loading, reload, setData } = useLoad(() => api.draft(id), [id])
  const [angles, setAngles] = useState<Angle[]>([])
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [sending, setSending] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!draft) return
    setSubject(draft.subject)
    setBody(draft.body)
    api
      .dossier(draft.person.id)
      .then((d) => setAngles(d.angles))
      .catch(() => setAngles([]))
  }, [draft])

  if (loading && !draft) return <Skeleton rows={10} />
  if (error || !draft) return <ErrorBox message={error ?? 'Not found'} retry={reload} />

  const changed = subject !== draft.subject || body !== draft.body
  const words = body.trim().split(/\s+/).filter(Boolean).length

  const update = (d: Draft) => {
    setData(d)
    onChange()
  }

  const save = async () => {
    setBusy(true)
    try {
      update(await api.editDraft(id, subject, body))
      toast('Edits saved')
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setBusy(false)
    }
  }

  const regenerate = async (angleId?: string) => {
    let confirmEdits = false
    if (draft.edited || changed) {
      if (!confirm('This replaces your edits with a new version. Continue?')) return
      confirmEdits = true
    }
    setBusy(true)
    try {
      update(await api.regenerate(id, angleId, confirmEdits))
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setBusy(false)
    }
  }

  const send = async () => {
    if (changed) {
      toast('Save your edits first, so the test message matches what you see.', 'error')
      return
    }
    setSending(true)
    try {
      const r = await api.testSend(id, newKey())
      if (r.status === 'failed' || r.status === 'unknown') toast(`Test send ${r.status}: ${r.error}`, 'error')
      else if (r.status === 'captured')
        toast(
          r.delivered_to === 'outbox only'
            ? `Saved in your test outbox: ${r.recipient_note ?? 'no inbox to deliver to'}`
            : `Saved in your test outbox, addressed to ${r.delivered_to}. Nothing went to the founder.`,
        )
      else toast(`Delivered to ${r.delivered_to}`)
      reload()
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setSending(false)
    }
  }

  const markSent = async () => {
    setBusy(true)
    try {
      await api.setStatus(draft.person.id, 'sent')
      toast(`${draft.person.name} marked as sent. Follow-up reminder set on Outreach.`)
      onChange()
      if (nav.next) nav.next()
      else reload()
    } catch (e) {
      toast((e as Error).message, 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className="editor">
      <div className="review-bar" aria-label="Review queue">
        <button className="btn small ghost" disabled={!nav.prev} onClick={nav.prev}>
          ← Previous
        </button>
        <span>
          Draft <strong>{nav.pos}</strong> of {nav.total}
        </span>
        <span className="grow" />
        {draft.status === 'drafted' && (
          <button
            className="btn small"
            disabled={busy || changed}
            title={changed ? 'Save your edits first' : 'Use this after you have sent the email yourself from your own inbox'}
            onClick={markSent}
          >
            I sent it{nav.next ? ', next' : ''}
          </button>
        )}
        <button className="btn small ghost" disabled={!nav.next} onClick={nav.next}>
          {draft.status === 'drafted' ? 'Skip' : 'Next'} →
        </button>
      </div>
      <header className="editor-head">
        <Avatar name={draft.person.name} />
        <div>
          <h2>{draft.person.name}</h2>
          <p className="muted">
            {draft.person.role}, {draft.person.company} ·{' '}
            {draft.status ? STATUS_LABEL[draft.status] : 'Not contacted'}
          </p>
        </div>
        <a className="btn ghost small" href={`#discover/${draft.person.id}`}>
          Dossier
        </a>
      </header>

      {angles.length > 0 && (
        <div className="angle-picker" role="radiogroup" aria-label="Angle">
          <span className="muted small">Angle</span>
          {angles.map((a) => (
            <button
              key={a.id}
              role="radio"
              aria-checked={draft.angle.id === a.id}
              className={`pill ${draft.angle.id === a.id ? 'on' : ''}`}
              disabled={busy}
              title={a.label}
              onClick={() => draft.angle.id !== a.id && regenerate(a.id)}
            >
              {a.kind === 'company_interest' ? 'Company interest' : a.label}
            </button>
          ))}
        </div>
      )}
      {draft.angle.kind === 'company_interest' && (
        <p className="notice warn">No shared background was found, so this is a company-interest email. It doesn't claim a connection.</p>
      )}

      <p className={`notice ${draft.generator === 'ai' ? '' : 'warn'}`} data-testid="draft-origin">
        {draft.edited ? (
          <strong>Edited by you. </strong>
        ) : null}
        {draft.generator === 'ai' ? (
          <>
            Written by AI ({draft.ai?.model}) and checked against the facts below. The checks lower the risk of an invented claim but
            can't rule it out, so read it before sending.
          </>
        ) : (
          <>Template email{draft.ai?.fallback_reason ? ` (AI not used: ${draft.ai.fallback_reason})` : ''}. Every sentence comes from a fact.</>
        )}
      </p>

      <label>
        Subject
        <input value={subject} maxLength={200} onChange={(e) => setSubject(e.target.value)} />
      </label>
      <label>
        Body <span className={`muted small ${words > 120 ? 'over' : ''}`}>{words} words</span>
        <textarea rows={14} value={body} onChange={(e) => setBody(e.target.value)} />
      </label>
      <div className="row">
        <button className="btn" disabled={!changed || busy} onClick={save}>
          Save edits
        </button>
        <button className="btn ghost" disabled={busy} onClick={() => regenerate()}>
          Regenerate wording
        </button>
        <span className="grow" />
        <button className="btn ghost" onClick={() => download(`/drafts/${id}/eml`, `overlap-draft-${id}.eml`).catch((e) => toast((e as Error).message, 'error'))}>
          Export .eml
        </button>
        <button className="btn primary" disabled={sending || busy} onClick={send}>
          {sending ? 'Sending…' : 'Send test to my inbox'}
        </button>
      </div>
      <p className="muted small">
        Test sends go only to you (your test inbox locally, your confirmed sign-in email when hosted), never to the founder. Once you've sent it from your own mail, “I sent it” marks the
        founder as contacted.
      </p>

      <section>
        <h3>Facts used</h3>
        {draft.edited && <p className="muted small">You've edited this draft; the list shows the facts behind the generated version.</p>}
        <ul className="facts-used">
          {draft.facts_used.map((u, i) => (
            <li key={i}>
              <span className="sentence">“{u.sentence}”</span>
              {u.facts.length === 0 && <span className="muted small"> no fact needed (greeting, ask or sign-off)</span>}
              {u.facts.map((f, j) => (
                <span key={j} className={`fact-tag ${f.side}`}>
                  {f.side === 'you' ? 'You' : 'Them'}: {f.kind} · {f.value}
                  {f.sources && <SourceLinks sources={f.sources} />}
                </span>
              ))}
            </li>
          ))}
        </ul>
      </section>

      {draft.deliveries.length > 0 && (
        <section>
          <h3>Test deliveries</h3>
          <ul className="plain">
            {draft.deliveries.map((d) => (
              <li key={d.id}>
                <span className={`badge ${d.status === 'failed' || d.status === 'unknown' ? 'danger' : ''}`}>{d.status}</span> via{' '}
                {d.transport} to {d.delivered_to} · {new Date(d.at).toLocaleString()}
                {d.error && <span className="muted small"> · {d.error}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}
    </article>
  )
}

function Outbox() {
  const { data, error, loading, reload } = useLoad(() => api.outbox(), [])
  const [open, setOpen] = useState<number | null>(null)
  if (loading && !data) return <Skeleton />
  if (error) return <ErrorBox message={error} retry={reload} />
  if (!data?.length)
    return (
      <Empty title="No test messages yet">
        <p>Open a draft and press “Send test to my inbox”.</p>
      </Empty>
    )
  return (
    <ul className="outbox">
      {data.map((d) => (
        <li key={d.id}>
          <button className="outbox-row" onClick={() => setOpen(open === d.id ? null : d.id)}>
            <span className="badge">{d.status}</span>
            <span>
              To <strong>{d.delivered_to}</strong> · intended for {d.intended_for}
            </span>
            <span className="muted small">{new Date(d.at).toLocaleString()}</span>
          </button>
          {open === d.id && (
            <>
              <pre className="raw">{d.readable ?? d.raw_message}</pre>
              <details className="raw-source">
                <summary>Raw message source</summary>
                <pre className="raw">{d.raw_message}</pre>
              </details>
            </>
          )}
        </li>
      ))}
    </ul>
  )
}

export default function Messages({ go, openId }: { go: Go; openId: number | null }) {
  const [tab, setTab] = useState<'drafts' | 'outbox'>('drafts')
  const { data, error, loading, reload } = useLoad(() => api.drafts(), [])
  const toast = useToast()

  useEffect(() => {
    if (!openId && data?.length && tab === 'drafts') go('messages', data[0].id)
  }, [data, openId, tab, go])

  return (
    <div className="page">
      <header className="page-head">
        <h1>Messages</h1>
        <div className="tabs" role="tablist">
          <button role="tab" aria-selected={tab === 'drafts'} className={tab === 'drafts' ? 'on' : ''} onClick={() => setTab('drafts')}>
            Drafts {data ? `(${data.length})` : ''}
          </button>
          <button role="tab" aria-selected={tab === 'outbox'} className={tab === 'outbox' ? 'on' : ''} onClick={() => setTab('outbox')}>
            Test outbox
          </button>
        </div>
      </header>
      {tab === 'outbox' && <Outbox />}
      {tab === 'drafts' && (
        <>
          {error && <ErrorBox message={error} retry={reload} />}
          {loading && !data && <Skeleton />}
          {data && data.length === 0 && (
            <Empty title="No drafts yet">
              <p>
                Open a founder on <a href="#discover">Discover</a> and pick an angle, or select several and draft them together.
              </p>
            </Empty>
          )}
          {data && data.length > 0 && (
            <div className="split-2">
              <ul className="draft-list">
                {data.map((d) => (
                  <li key={d.id}>
                    <button className={openId === d.id ? 'active' : ''} onClick={() => go('messages', d.id)}>
                      <Avatar name={d.person.name} />
                      <span>
                        <strong>{d.person.name}</strong>
                        <small>{d.person.company}</small>
                        <small className="muted">
                          {d.generator === 'ai' ? 'AI · ' : 'template · '}
                          {d.edited ? 'edited · ' : ''}
                          {d.status && d.status !== 'drafted' ? STATUS_LABEL[d.status] ?? d.status : 'not sent yet'}
                          {d.deliveries.length ? ` · ${d.deliveries.length} test` : ''}
                        </small>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
              {openId ? (
                <Editor
                  key={openId}
                  id={openId}
                  onChange={() => {
                    reload()
                  }}
                  nav={(() => {
                    const i = data.findIndex((d) => d.id === openId)
                    return {
                      pos: i + 1,
                      total: data.length,
                      prev: i > 0 ? () => go('messages', data[i - 1].id) : undefined,
                      next: i >= 0 && i < data.length - 1 ? () => go('messages', data[i + 1].id) : undefined,
                    }
                  })()}
                />
              ) : (
                <Empty title="Pick a draft" />
              )}
            </div>
          )}
          {openId && data && !data.some((d) => d.id === openId) && !loading && (
            <ErrorBox
              message="That draft doesn't exist any more."
              retry={() => {
                toast('Showing your drafts')
                go('messages')
              }}
            />
          )}
        </>
      )}
    </div>
  )
}


import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import type { Signal, Source } from './api'

type Toast = { id: number; text: string; tone: 'ok' | 'error' }
const ToastContext = createContext<(text: string, tone?: 'ok' | 'error') => void>(() => {})

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])
  const push = useCallback((text: string, tone: 'ok' | 'error' = 'ok') => {
    const id = Date.now() + Math.random()
    setToasts((t) => [...t, { id, text, tone }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4000)
  }, [])
  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.tone}`}>
            {t.text}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

export const useToast = () => useContext(ToastContext)

/** Load data with loading / error / reload handled the same way on every screen. */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0)
  useEffect(() => {
    let live = true
    setLoading(true)
    load()
      .then((d) => {
        if (live) {
          setData(d)
          setError(null)
        }
      })
      .catch((e: Error) => live && setError(e.message))
      .finally(() => live && setLoading(false))
    return () => {
      live = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])
  return { data, error, loading, reload: () => setTick((t) => t + 1), setData }
}

export function Skeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="skeleton" aria-busy="true">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="skeleton-row" />
      ))}
    </div>
  )
}

export function ErrorBox({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div className="error-box" role="alert">
      <span>{message}</span>
      {retry && (
        <button className="btn small" onClick={retry}>
          Retry
        </button>
      )}
    </div>
  )
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <h3>{title}</h3>
      {children}
    </div>
  )
}

export function Avatar({ name }: { name: string }) {
  const initials = name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0])
    .join('')
  let hue = 0
  for (const c of name) hue = (hue * 31 + c.charCodeAt(0)) % 360
  return (
    <span className="avatar" style={{ background: `hsl(${hue} 45% 88%)`, color: `hsl(${hue} 45% 30%)` }}>
      {initials}
    </span>
  )
}

export function ScoreBar({ value, label }: { value: number; label: string }) {
  return (
    <span className="score" title={`${label}: ${value}/100`}>
      <span className="score-track">
        <span className="score-fill" style={{ width: `${value}%` }} />
      </span>
      <span className="score-num">{value}</span>
    </span>
  )
}

export function SourceLinks({ sources }: { sources: Source[] }) {
  if (!sources.length) return null
  return (
    <span className="sources">
      {sources.map((s, i) => (
        <a key={i} href={s.url} target="_blank" rel="noreferrer noopener" title={`${s.title ?? s.url} · retrieved ${s.retrieved_at}`}>
          {s.kind.replace('_', ' ')}
        </a>
      ))}
    </span>
  )
}

const STATE_LABEL = { match: 'match', no_match: 'no match', unknown: 'unknown' }

export function SignalList({ signals }: { signals: Signal[] }) {
  return (
    <ul className="signals">
      {signals.map((s) => (
        <li key={s.key} className={`signal ${s.state}`}>
          <span className={`state ${s.state}`}>{STATE_LABEL[s.state]}</span>
          <span className="signal-body">
            <strong>{s.label}</strong>
            <span className="muted"> · {s.state === 'match' ? `+${s.points}` : `0/${s.max_points}`}</span>
            <br />
            <span>{s.reason}</span>
            {s.user_evidence?.excerpt && <span className="excerpt">You: “{s.user_evidence.excerpt}”</span>}
            {s.founder_evidence && <SourceLinks sources={s.founder_evidence.sources} />}
          </span>
        </li>
      ))}
    </ul>
  )
}

export function newKey() {
  return crypto.randomUUID()
}

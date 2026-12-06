import { accessToken, authEnabled } from './auth'

export type Source = { url: string; kind: string; title?: string | null; retrieved_at: string }
export type Fact = { id: number | null; kind: string; value: string; detail?: string | null; sources: Source[] }

export type ProfileFact = {
  id?: number
  kind: 'education' | 'employer' | 'project' | 'skill' | 'interest' | 'city' | 'headline'
  value: string
  excerpt?: string | null
  section?: string | null
  origin: 'cv' | 'manual' | 'answer'
}
export type Answers = {
  target_roles: string[]
  target_sectors: string[]
  stages: string[]
  city: string
  headline: string
  interests: string[]
}
export type Profile = {
  exists: boolean
  name: string
  email: string
  answers: Answers
  facts: ProfileFact[]
  has_cv: boolean
  updated_at: string | null
}
export type Proposal = {
  facts: ProfileFact[]
  suggested?: { name: string; email: string; city: string }
  sections_found: string[]
  sections_missing: string[]
  scanned: boolean
  message: string
}

export type Connection = { key: string; kind: 'shared' | 'career'; label: string; reason: string }
export type PersonRow = {
  rank: number
  id: number
  name: string
  role: string
  company: { name: string; slug: string }
  sectors: string[]
  stage: string | null
  education: string[]
  employers: string[]
  career_fit: number
  shared_background: number
  rank_score: number
  below_floor: boolean
  top_reason: string
  connections: Connection[]
  known_signals: number
  total_signals: number
  evidence_count: number
  status: string | null
  draft_id: number | null
}
export type Signal = {
  key: string
  label: string
  state: 'match' | 'no_match' | 'unknown'
  points: number
  max_points: number
  reason: string
  user_evidence: { kind: string; value: string; excerpt?: string | null } | null
  founder_evidence: { kind: string; value: string; detail?: string | null; sources: Source[] } | null
}
export type Angle = {
  id: string
  kind: 'shared' | 'career' | 'company_interest'
  label: string
  strength: number
  user_evidence: Signal['user_evidence']
  founder_evidence: Signal['founder_evidence']
}
export type Dossier = {
  id: number
  name: string
  role: string
  company: { id: number; slug: string; name: string; website: string; why_selected: string; facts: Fact[] }
  facts: Fact[]
  score: {
    career_fit: number
    shared_background: number
    rank_score: number
    below_floor: boolean
    top_reason: string
    known_signals: number
    total_signals: number
    career: Signal[]
    shared: Signal[]
  }
  angles: Angle[]
  connections: Connection[]
  email: { label: string; redacted: string | null; summary: Record<string, unknown> }
  outreach: { status: string; follow_up_on: string | null; notes: string } | null
  draft_id: number | null
  evidence_count: number
}
export type Delivery = {
  id: number
  draft_id?: number
  transport: string
  delivered_to: string
  intended_for?: string
  status: string
  error: string | null
  raw_message?: string | null
  readable?: string | null
  at: string
  duplicate?: boolean
  recipient_note?: string
}
export type Draft = {
  id: number
  person: { id: number; name: string; role: string; company: string }
  angle: Angle
  variant: number
  subject: string
  body: string
  facts_used: { sentence: string; facts: { side: 'you' | 'them'; kind: string; value: string; excerpt?: string | null; sources?: Source[] }[] }[]
  generator: 'ai' | 'template'
  ai: { model: string; attempts: number; latency_ms: number; tokens: number; errors: string[]; fallback_reason: string | null } | null
  edited: boolean
  created_at: string
  updated_at: string
  status: string | null
  deliveries: Delivery[]
}
export type OutreachRow = {
  person_id: number
  status: string
  follow_up_on: string | null
  notes: string
  updated_at: string
  name: string
  role: string
  company: string
  draft_id: number | null
}
export type Pipeline = {
  simulated: boolean
  funnel: Record<'drafted' | 'sent' | 'replied' | 'call_booked', number>
  follow_ups_due: OutreachRow[]
  people: OutreachRow[]
}
export type Coverage = {
  companies: number
  founders: number
  facts: number
  sources: number
  sources_by_kind: Record<string, number>
  sectors: Record<string, number>
  companies_with: Record<string, number>
  founders_with: Record<string, number>
  email_discovery: { researched: number; by_label: Record<string, number> }
}
export type Company = {
  id: number
  slug: string
  name: string
  website: string
  why_selected: string
  facts: Fact[]
  people: { id: number; name: string; role: string; facts: Fact[] }[]
}
export type Health = {
  db: string
  transport: string
  auth: 'none' | 'supabase'
  test_inbox: string | null
  smtp_configured: boolean
  llm: string
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** Hosted builds point at the API's own domain; locally Vite proxies /api to port 8000. */
const API_BASE = `${(import.meta.env.VITE_API_BASE as string | undefined) ?? ''}/api`

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = {}
  const init: RequestInit = { method, headers }
  if (body instanceof FormData) init.body = body
  else if (body !== undefined) {
    init.body = JSON.stringify(body)
    headers['Content-Type'] = 'application/json'
  }
  const token = await accessToken()
  if (token) headers.Authorization = `Bearer ${token}`
  try {
    return await fetch(`${API_BASE}${path}`, init)
  } catch {
    throw new ApiError(0, authEnabled ? "Can't reach the server. Try again in a minute." : "Can't reach the backend. Is it running on port 8000?")
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await send(method, path, body)
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`
    try {
      const data = await res.json()
      if (typeof data.detail === 'string') message = data.detail
      else if (Array.isArray(data.detail)) message = data.detail.map((d: { msg: string }) => d.msg).join('; ')
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, message)
  }
  return res.json() as Promise<T>
}

/** File downloads go through fetch so the session token is sent (a plain link can't carry it). */
export async function download(path: string, filename: string): Promise<void> {
  const res = await send('GET', path)
  if (!res.ok) throw new ApiError(res.status, `${res.status} ${res.statusText}`)
  const href = URL.createObjectURL(await res.blob())
  const a = Object.assign(document.createElement('a'), { href, download: filename })
  a.click()
  URL.revokeObjectURL(href)
}

export const api = {
  health: () => request<Health>('GET', '/health'),
  profile: () => request<Profile>('GET', '/profile'),
  uploadCv: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Proposal>('POST', '/profile/cv', form)
  },
  pasteProfile: (text: string) => request<Proposal>('POST', '/profile/text', { text }),
  saveProfile: (p: { name: string; email: string; answers: Answers; facts: ProfileFact[] }) =>
    request<Profile>('PUT', '/profile', p),
  resetProfile: () => request<{ reset: boolean }>('DELETE', '/profile'),
  deleteAccount: () => request<{ deleted: boolean }>('DELETE', '/account'),
  people: (params: Record<string, string>) =>
    request<{ alpha: number; profile_facts: number; people: PersonRow[] }>(
      'GET',
      `/people?${new URLSearchParams(params)}`,
    ),
  dossier: (id: number, alpha?: number) =>
    request<Dossier>('GET', `/people/${id}${alpha !== undefined ? `?alpha=${alpha}` : ''}`),
  createDraft: (person_id: number, angle_id?: string, replace = false, confirm_overwrite_edits = false) =>
    request<Draft>('POST', '/drafts', { person_id, angle_id, replace, confirm_overwrite_edits }),
  bulkDrafts: (person_ids: number[]) =>
    request<{ created: number[]; skipped: number[] }>('POST', '/drafts/bulk', { person_ids }),
  drafts: () => request<Draft[]>('GET', '/drafts'),
  draft: (id: number) => request<Draft>('GET', `/drafts/${id}`),
  editDraft: (id: number, subject: string, body: string) => request<Draft>('PATCH', `/drafts/${id}`, { subject, body }),
  regenerate: (id: number, angle_id?: string, confirm_overwrite_edits = false) =>
    request<Draft>('POST', `/drafts/${id}/regenerate`, { angle_id, confirm_overwrite_edits }),
  testSend: (id: number, idempotency_key: string) =>
    request<Delivery>('POST', `/drafts/${id}/test-send`, { idempotency_key }),
  outbox: () => request<Delivery[]>('GET', '/outbox'),
  outreach: () => request<Pipeline>('GET', '/outreach'),
  nudge: (pid: number) => request<{ subject: string; body: string }>('GET', `/outreach/${pid}/nudge`),
  setStatus: (pid: number, to: string) => request<{ status: string }>('POST', `/outreach/${pid}/status`, { to }),
  editOutreach: (pid: number, patch: { notes?: string; follow_up_on?: string | null }) =>
    request<OutreachRow>('PATCH', `/outreach/${pid}`, patch),
  events: (pid: number) => request<{ kind: string; detail: string; at: string }[]>('GET', `/events?person_id=${pid}`),
  transitions: () => request<Record<string, string[]>>('GET', '/transitions'),
  coverage: () => request<Coverage>('GET', '/data/coverage'),
  companies: () => request<Company[]>('GET', '/companies'),
  settings: () => request<{ alpha: number }>('GET', '/settings'),
  saveSettings: (alpha: number) => request<{ alpha: number }>('PUT', '/settings', { alpha }),
}

export const STATUS_LABEL: Record<string, string> = {
  drafted: 'Drafted',
  sent: 'Sent',
  replied: 'Replied',
  call_booked: 'Call booked',
  closed: 'Closed',
  no_reply: 'No reply',
}

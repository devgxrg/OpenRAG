import * as Sentry from '@sentry/react'

const BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8001/api/v1/askai'

function sessionId(): string {
  let id = localStorage.getItem('openrag-session')
  if (!id) {
    id = crypto.randomUUID()
    localStorage.setItem('openrag-session', id)
  }
  return id
}
const SESSION = sessionId()

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message)
  }
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, { ...init, headers: { ...init.headers, 'X-Session-Id': SESSION } })
  } catch {
    throw new ApiError("Can't reach the server. Check your connection and try again.", 0)
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    const down = res.status >= 502 // 502-504 come from the proxy, so the backend itself is down
    if (down) Sentry.captureMessage(`Backend unreachable: ${res.status} on ${path.split('/')[1]}`, 'error')
    const detail =
      typeof body?.detail === 'string'
        ? body.detail
        : down
          ? 'The server is down or restarting. Try again in a minute.'
          : 'The server hit an unexpected error. It has been reported; try again in a moment.'
    throw new ApiError(detail, res.status)
  }
  return res.json()
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: body === undefined ? undefined : JSON.stringify(body),
})

export type Source = {
  id: number
  source: string
  location: string
  page?: string | null
  content: string
  full_content: string
  content_type: string
}

export type Route = {
  searched: number
  best: number | null
  gate: number
  found: boolean
  follow_up: string[]
  model: string | null
  backup: boolean
  unsupported: number
}

export type Message = {
  id: string
  text: string
  sender: 'user' | 'bot'
  timestamp: string
  sources: Source[]
  route: Route | null
}

export type Chat = { id: string; title: string }

export type Job = { job_id: string; name: string; status: string; stage: string; progress: number; error?: string | null }

export type Docs = { pdfs: { name: string; chunks: number; status: string }[] }

export type Sample = {
  id: string
  file: string
  title: string
  kind: string
  pages: number
  credit: string
  url: string
  questions: string[]
}

export const api = {
  chats: () => call<Chat[]>('/chats'),
  newChat: () => call<Chat>('/chats', { method: 'POST' }),
  deleteChat: (id: string) => call(`/chats/${id}`, { method: 'DELETE' }),
  messages: (id: string) => call<Message[]>(`/chats/${id}`),
  ask: (id: string, message: string) =>
    call<{ reply: string; sources: Source[]; route: Route | null }>(`/chats/${id}/messages`, json('POST', { message })),
  docs: (id: string) => call<Docs>(`/chats/${id}/docs`),
  removeDoc: (id: string, name: string) => call(`/chats/${id}/pdfs/${encodeURIComponent(name)}`, { method: 'DELETE' }),
  upload: (id: string, file: File) => {
    const form = new FormData()
    form.append('pdf', file)
    return call<{ job_id: string }>(`/chats/${id}/upload-pdf`, { method: 'POST', body: form })
  },
  samples: () => call<Sample[]>('/samples'),
  addSample: (id: string, sample: string) => call<{ job_id: string }>(`/chats/${id}/samples/${sample}`, { method: 'POST' }),
  status: () => call<{ notices: string[] }>('/status').then((r) => r.notices),
  job: (jobId: string) => call<Job & { error: string | null }>(`/upload-status/${jobId}`),
}

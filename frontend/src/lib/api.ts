export type User = { id: string; email: string; full_name: string; role: 'super_admin' | 'admin' | 'ca' | 'user' }

const KEY = 'taxai_token'
export const token = { get: () => localStorage.getItem(KEY), set: (t: string) => localStorage.setItem(KEY, t), clear: () => localStorage.removeItem(KEY) }

export class ApiError extends Error {
  status: number
  constructor(status: number, msg: string) { super(msg); this.status = status }
}

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown; form?: FormData } = {}): Promise<T> {
  const headers: Record<string, string> = {}
  const t = token.get()
  if (t) headers.Authorization = `Bearer ${t}`
  if (opts.body) headers['Content-Type'] = 'application/json'
  const r = await fetch(path, { method: opts.method ?? (opts.body || opts.form ? 'POST' : 'GET'), headers,
    body: opts.form ?? (opts.body ? JSON.stringify(opts.body) : undefined) })
  if (r.status === 401) { token.clear(); if (!path.includes('/auth/')) location.href = '/login' }
  if (!r.ok) {
    let msg = r.statusText
    try { const j = await r.json(); msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail) } catch { /* ignore */ }
    throw new ApiError(r.status, msg)
  }
  return r.json()
}

export type Source = { marker: string; chunk_id: string; title: string; act_name: string | null; label: string; page: number | null; url: string | null; score: number; effective_from: string | null; status: string }

/** POST + parse Server-Sent Events from /api/chat/stream. */
export async function streamChat(body: object, on: (ev: any) => void) {
  const r = await fetch('/api/chat/stream', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token.get()}` }, body: JSON.stringify(body) })
  if (!r.ok || !r.body) throw new ApiError(r.status, (await r.json().catch(() => ({}))).detail ?? 'Request failed')
  const reader = r.body.getReader(); const dec = new TextDecoder(); let buf = ''
  for (;;) {
    const { done, value } = await reader.read(); if (done) break
    buf += dec.decode(value, { stream: true })
    const parts = buf.split('\n\n'); buf = parts.pop() ?? ''
    for (const p of parts) if (p.startsWith('data:')) on(JSON.parse(p.slice(5)))
  }
}

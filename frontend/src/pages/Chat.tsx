import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Copy, FileDown, MessageSquarePlus, Send, ThumbsDown, ThumbsUp, X } from 'lucide-react'
import { api, streamChat, type Source } from '../lib/api'
import { Button } from '../components/ui/button'
import { Badge, Input } from '../components/ui/card'

type Msg = { id?: string; role: 'user' | 'assistant'; content: string; sources?: Source[]; status?: string; streaming?: boolean; rated?: number }
const SUGGESTED = ['What is the charge of income-tax under the Act?', 'Explain the provisions on TDS on salary', 'Section 80C ki limit kya hai? (AY 2025-26)', 'Compare old Act and new Act provisions on capital gains']
const YEARS = ['2026-27', '2027-28', '2025-26', '2024-25']

/** Render **bold**, [S1] citation chips and line breaks; text is never injected as HTML (XSS-safe). */
function Rich({ text, sources, onCite }: { text: string; sources?: Source[]; onCite: (s: Source) => void }) {
  return <>{text.split('\n').map((line, i) => (
    <p key={i} className="min-h-[1em]">{line.split(/(\*\*[^*]+\*\*|\[S\d+\])/g).map((part, j) => {
      if (part.startsWith('**')) return <strong key={j} className="text-navy">{part.slice(2, -2)}</strong>
      const m = part.match(/^\[(S\d+)\]$/)
      if (m) { const s = sources?.find(x => x.marker === m[1]); return s ? <button key={j} onClick={() => onCite(s)} className="mx-0.5 cursor-pointer rounded bg-blue-50 px-1 text-xs font-semibold text-brand hover:bg-blue-100">{m[1]}</button> : <span key={j}>{part}</span> }
      return <span key={j}>{part}</span>
    })}</p>))}</>
}

export default function Chat() {
  const { cid } = useParams(); const nav = useNavigate(); const qc = useQueryClient()
  const [msgs, setMsgs] = useState<Msg[]>([]); const [q, setQ] = useState(''); const [year, setYear] = useState('2026-27')
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(''); const [cite, setCite] = useState<any>(null)
  const convId = useRef<string | undefined>(cid); const created = useRef<string | undefined>(undefined); const end = useRef<HTMLDivElement>(null)
  const history = useQuery({ queryKey: ['convs'], queryFn: () => api<any[]>('/api/conversations') })

  useEffect(() => { convId.current = cid
    if (cid && created.current === cid) return   // conversation we just created in this page: state is already complete
    if (!cid) { setMsgs([]); return }
    api(`/api/conversations/${cid}`).then(c => setMsgs(c.messages.map((m: any) => ({ id: m.id, role: m.role, content: m.content, status: m.meta?.status, sources: m.citations })))).catch(() => nav('/chat'))
  }, [cid])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [msgs])

  async function send(text: string) {
    if (!text.trim() || busy) return
    setErr(''); setBusy(true); setQ('')
    setMsgs(m => [...m, { role: 'user', content: text }, { role: 'assistant', content: '', streaming: true }])
    const patch = (p: Partial<Msg>) => setMsgs(m => { const c = [...m]; c[c.length - 1] = { ...c[c.length - 1], ...p }; return c })
    try {
      await streamChat({ question: text, conversation_id: convId.current, tax_year: year }, ev => {
        if (ev.type === 'meta') patch({ sources: ev.sources })
        else if (ev.type === 'token') setMsgs(m => { const c = [...m]; const l = c[c.length - 1]; c[c.length - 1] = { ...l, content: l.content + ev.text }; return c })
        else if (ev.type === 'final') {
          patch({ content: ev.answer, sources: ev.sources, status: ev.status, streaming: false, id: ev.message_id })
          if (!convId.current && ev.conversation_id) { convId.current = ev.conversation_id; created.current = ev.conversation_id; nav(`/chat/${ev.conversation_id}`, { replace: true }) }
          qc.invalidateQueries({ queryKey: ['convs'] })
        } else if (ev.type === 'error') { setErr(ev.message); setMsgs(m => m.slice(0, -1)) }
      })
    } catch (e: any) { setErr(e.message); setMsgs(m => m.slice(0, -1)) } finally { setBusy(false) }
  }
  async function openCite(s: Source) { setCite(await api(`/api/chunks/${s.chunk_id}`).catch(() => ({ title: s.title, text: 'Could not load source.' }))) }
  async function rate(m: Msg, rating: number) { if (!m.id) return; await api(`/api/messages/${m.id}/feedback`, { body: { rating } }); setMsgs(x => x.map(y => y === m ? { ...y, rated: rating } : y)) }

  return (
    <div className="flex h-full">
      <div className="hidden w-56 shrink-0 flex-col border-r border-line p-3 lg:flex">
        <Button variant="outline" size="sm" onClick={() => nav('/chat')}><MessageSquarePlus size={14} />New conversation</Button>
        <div className="mt-3 space-y-1 overflow-y-auto text-sm">
          {history.data?.map(c => <button key={c.id} onClick={() => nav(`/chat/${c.id}`)} className={`block w-full cursor-pointer truncate rounded px-2 py-1.5 text-left hover:bg-soft ${c.id === cid ? 'bg-soft font-medium' : ''}`}>{c.title}</button>)}
        </div>
      </div>
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="no-print flex items-center justify-between border-b border-line px-6 py-3">
          <h1 className="font-semibold text-navy">AI Tax Chat</h1>
          <label className="flex items-center gap-2 text-sm text-slate-600">Tax year
            <select value={year} onChange={e => setYear(e.target.value)} className="h-8 rounded-md border border-line px-2 text-sm">{YEARS.map(y => <option key={y}>{y}</option>)}</select></label>
        </div>
        <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
          {msgs.length === 0 && <div className="mx-auto max-w-xl pt-10 text-center">
            <p className="mb-1 text-lg font-semibold text-navy">Ask about Indian income-tax law and audit</p>
            <p className="mb-5 text-sm text-slate-500">Answers cite approved sources in the knowledge base, including legislation and audit guidance.</p>
            <div className="grid gap-2 sm:grid-cols-2">{SUGGESTED.map(s => <button key={s} onClick={() => send(s)} className="cursor-pointer rounded-lg border border-line p-3 text-left text-sm hover:bg-soft">{s}</button>)}</div></div>}
          {msgs.map((m, i) => (
            <div key={i} className={m.role === 'user' ? 'flex justify-end' : ''}>
              <div className={m.role === 'user' ? 'max-w-[80%] rounded-lg bg-navy px-4 py-2 text-sm text-white' : 'max-w-3xl space-y-2 text-sm leading-relaxed'}>
                {m.role === 'user' ? m.content : <>
                  {m.status === 'clarification' && <Badge tone="amber">Clarification needed</Badge>}
                  {m.status === 'no_evidence' && <Badge tone="red">Not verified</Badge>}
                  <Rich text={m.content || (m.streaming ? '…' : '')} sources={m.sources} onCite={openCite} />
                  {!!m.sources?.length && <div className="flex flex-wrap gap-2 pt-1">{m.sources.map(s => (
                    <button key={s.marker} onClick={() => openCite(s)} className="cursor-pointer rounded border border-line px-2 py-1 text-left text-xs hover:bg-soft">
                      <b className="text-brand">{s.marker}</b> {s.label} · {s.act_name ?? s.title}{s.page ? ` · p.${s.page}` : ''}</button>))}</div>}
                  {!m.streaming && m.content && <div className="no-print flex gap-1 pt-1 text-slate-500">
                    <Button variant="ghost" size="icon" title="Copy" onClick={() => navigator.clipboard.writeText(m.content)}><Copy size={14} /></Button>
                    <Button variant="ghost" size="icon" title="Export to PDF" onClick={() => window.print()}><FileDown size={14} /></Button>
                    {m.id && <><Button variant="ghost" size="icon" title="Helpful" onClick={() => rate(m, 1)}><ThumbsUp size={14} className={m.rated === 1 ? 'text-brand' : ''} /></Button>
                      <Button variant="ghost" size="icon" title="Not helpful" onClick={() => rate(m, -1)}><ThumbsDown size={14} className={m.rated === -1 ? 'text-red-600' : ''} /></Button></>}</div>}
                </>}
              </div></div>))}
          {err && <p role="alert" className="rounded border border-red-200 bg-red-50 p-3 text-sm text-red-700">{err}</p>}
          <div ref={end} />
        </div>
        <form onSubmit={e => { e.preventDefault(); send(q) }} className="no-print flex gap-2 border-t border-line p-4">
          <Input value={q} onChange={e => setQ(e.target.value)} maxLength={4000} placeholder="Ask in English, Hindi or Hinglish…" disabled={busy} />
          <Button disabled={busy || !q.trim()}><Send size={14} />Send</Button>
        </form>
      </div>
      {cite && <div className="fixed inset-y-0 right-0 z-10 w-full max-w-md overflow-y-auto border-l border-line bg-white p-5 shadow-lg">
        <div className="mb-3 flex items-start justify-between"><div><h2 className="font-semibold text-navy">{cite.title}</h2>
          <p className="text-xs text-slate-500">{cite.act} {cite.section ? `· Section ${cite.section}` : cite.rule ? `· Rule ${cite.rule}` : ''} {cite.page ? `· Page ${cite.page}` : ''}</p></div>
          <Button variant="ghost" size="icon" onClick={() => setCite(null)}><X size={16} /></Button></div>
        {cite.chapter && <p className="mb-2 text-xs text-slate-500">{cite.chapter}</p>}
        <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed">{cite.text}</pre>
        {cite.source_url && <a className="mt-3 inline-block text-sm text-brand underline" href={cite.source_url} target="_blank" rel="noreferrer noopener">Official source</a>}
      </div>}
    </div>)
}

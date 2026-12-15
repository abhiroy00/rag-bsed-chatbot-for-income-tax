import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ChevronDown, ChevronRight } from 'lucide-react'
import { api } from '../lib/api'
import { Card } from '../components/ui/card'

export default function Explorer() {
  const acts = useQuery({ queryKey: ['acts'], queryFn: () => api<{ act: string; sections: number }[]>('/api/acts') })
  const [act, setAct] = useState('Income-tax Act, 2025'); const [open, setOpen] = useState<Record<string, boolean>>({}); const [sel, setSel] = useState<string | null>(null)
  const tree = useQuery({ queryKey: ['tree', act], queryFn: () => api<any[]>(`/api/acts/tree?act=${encodeURIComponent(act)}`) })
  const sec = useQuery({ queryKey: ['sec', act, sel], enabled: !!sel, queryFn: () => api<any>(`/api/acts/section?act=${encodeURIComponent(act)}&number=${encodeURIComponent(sel!)}`) })
  return (
    <div className="flex h-full flex-col p-6">
      <h1 className="text-xl font-semibold text-navy">Income-tax Act Explorer</h1>
      <div className="my-3 flex gap-2">{acts.data?.map(a => (
        <button key={a.act} onClick={() => { setAct(a.act); setSel(null) }} className={`cursor-pointer rounded-md border px-3 py-1.5 text-sm ${a.act === act ? 'border-navy bg-navy text-white' : 'border-line hover:bg-soft'}`}>{a.act} <span className="opacity-70">({a.sections})</span></button>))}</div>
      <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[22rem_1fr]">
        <Card className="overflow-y-auto p-2">
          {tree.data?.length === 0 && <p className="p-3 text-sm text-slate-500">No approved sections for this Act yet. Ingest and approve the official document first.</p>}
          {tree.data?.map(c => (<div key={c.chapter}>
            <button onClick={() => setOpen({ ...open, [c.chapter]: !open[c.chapter] })} className="flex w-full cursor-pointer items-center gap-1 rounded px-2 py-1.5 text-left text-sm font-medium text-navy hover:bg-soft">
              {open[c.chapter] ? <ChevronDown size={14} /> : <ChevronRight size={14} />}{c.chapter}</button>
            {open[c.chapter] && c.sections.map((s: any) => (
              <button key={s.section} onClick={() => setSel(s.section)} className={`block w-full cursor-pointer truncate rounded py-1 pl-8 pr-2 text-left text-xs hover:bg-soft ${sel === s.section ? 'bg-soft font-semibold' : ''}`}>{s.section}. {s.heading}</button>))}
          </div>))}
        </Card>
        <Card className="overflow-y-auto">{!sel ? <p className="text-sm text-slate-500">Select a section.</p> : sec.data && <>
          <p className="text-xs text-slate-500">{sec.data.act} · {sec.data.chapter} · page {sec.data.page} · {sec.data.title}</p>
          <h2 className="mb-3 text-lg font-semibold text-navy">Section {sec.data.section}. {sec.data.heading}</h2>
          <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed">{sec.data.text}</pre>
          {sec.data.source_url && <a className="mt-3 inline-block text-sm text-brand underline" href={sec.data.source_url} target="_blank" rel="noreferrer noopener">Official source</a>}</>}</Card>
      </div>
    </div>)
}

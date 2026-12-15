import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { Card, Input } from '../components/ui/card'
import { Button } from '../components/ui/button'

export default function Sections() {
  const [q, setQ] = useState(''); const [num, setNum] = useState(''); const [act, setAct] = useState(''); const [run, setRun] = useState<string | null>(null)
  const res = useQuery({ queryKey: ['sec', run], enabled: run !== null, queryFn: () => api<any[]>(`/api/sections/search?${new URLSearchParams({ q, number: num, ...(act ? { act } : {}) })}`) })
  return (
    <div className="space-y-4 p-6">
      <h1 className="text-xl font-semibold text-navy">Section Search</h1>
      <p className="text-sm text-slate-500">Searches approved, indexed sections only. The two Acts are kept separate – section numbers do not map one-to-one.</p>
      <form className="flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); setRun(`${q}|${num}|${act}|${Date.now()}`) }}>
        <select value={act} onChange={e => setAct(e.target.value)} className="h-9 rounded-md border border-line px-2 text-sm"><option value="">Both Acts</option><option>Income-tax Act, 2025</option><option>Income-tax Act, 1961</option></select>
        <Input className="w-32" placeholder="Section no." value={num} onChange={e => setNum(e.target.value)} />
        <Input className="min-w-60 flex-1" placeholder="Keyword in heading or text" value={q} onChange={e => setQ(e.target.value)} /><Button>Search</Button></form>
      {res.data?.length === 0 && <p className="text-sm text-slate-500">No approved sections matched.</p>}
      {res.data?.map((s, i) => <Card key={i}><div className="mb-1 text-xs text-slate-500">{s.act} {s.chapter ? `· ${s.chapter}` : ''} {s.page ? `· p.${s.page}` : ''}</div>
        <h2 className="font-semibold text-navy">Section {s.section}. {s.heading}</h2><pre className="mt-2 whitespace-pre-wrap font-sans text-sm">{s.text}</pre></Card>)}
    </div>)
}

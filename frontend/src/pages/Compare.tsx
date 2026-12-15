import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { AlertTriangle } from 'lucide-react'
import { api } from '../lib/api'
import { Button } from '../components/ui/button'
import { Badge, Card, Input } from '../components/ui/card'

const Side = ({ title, d }: { title: string; d: any }) => (
  <Card><h2 className="mb-2 font-semibold text-navy">{title}</h2>
    {!d ? <p className="text-sm text-slate-500">No section selected / mapped.</p> : d.missing ? <p className="text-sm text-amber-700">Section {d.section} is not in the approved knowledge base.</p> : <>
      <p className="text-xs text-slate-500">{d.chapter} · page {d.page}</p><h3 className="mb-2 font-medium">Section {d.section}. {d.heading}</h3>
      <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed">{d.text}</pre></>}</Card>)

export default function Compare() {
  const [o, setO] = useState(''); const [n, setN] = useState('')
  const m = useMutation({ mutationFn: () => api<any>(`/api/compare?${new URLSearchParams({ ...(o ? { old: o } : {}), ...(n ? { new: n } : {}) })}`) })
  return (
    <div className="space-y-4 p-6">
      <h1 className="text-xl font-semibold text-navy">Old vs New Act Comparison</h1>
      <p className="text-sm text-slate-500">Enter a section of either Act; a stored mapping is used if one exists. Equal numbers in the two Acts are <b>not</b> assumed to correspond.</p>
      <form className="flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); m.mutate() }}>
        <Input className="w-48" placeholder="1961 Act section (e.g. 80C)" value={o} onChange={e => setO(e.target.value)} />
        <Input className="w-48" placeholder="2025 Act section" value={n} onChange={e => setN(e.target.value)} /><Button disabled={!o && !n}>Compare</Button></form>
      {m.error && <p role="alert" className="text-sm text-red-600">{(m.error as Error).message}</p>}
      {m.data && <>
        <div className="flex items-start gap-2 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm">{m.data.warning ? <><AlertTriangle size={16} className="mt-0.5 shrink-0 text-amber-600" />{m.data.warning}</> : <><Badge tone="green">Verified mapping</Badge>{m.data.mapping?.note} <span className="text-xs text-slate-500">Source: {m.data.mapping?.source}</span></>}</div>
        <div className="grid gap-4 lg:grid-cols-2"><Side title="Income-tax Act, 1961" d={m.data.old} /><Side title="Income-tax Act, 2025" d={m.data.new} /></div></>}
    </div>)
}

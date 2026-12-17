import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Upload, X } from 'lucide-react'
import { api } from '../lib/api'
import { isStaff, useAuth } from '../auth'
import { Button } from '../components/ui/button'
import { Badge, Card, Input } from '../components/ui/card'

const CATS = ['act', 'rules', 'finance_act', 'notification', 'circular', 'faq', 'form', 'guidance', 'other']
const tone = (s: string) => s === 'approved' ? 'green' : s === 'pending' ? 'amber' : s === 'rejected' ? 'red' : 'gray'
const fmt = (d?: string | null) => d ? new Date(d).toLocaleDateString('en-IN') : '—'

export default function Documents() {
  const { user } = useAuth(); const qc = useQueryClient(); const staff = isStaff(user)
  const docs = useQuery({ queryKey: ['docs'], queryFn: () => api<any[]>('/api/documents') })
  const review = useMutation({ mutationFn: (v: { id: string; a: string }) => api(`/api/documents/versions/${v.id}/${v.a}`, { method: 'POST', body: {} }), onSuccess: () => qc.invalidateQueries({ queryKey: ['docs'] }) })
  const [msg, setMsg] = useState('')
  const up = useMutation({ mutationFn: (fd: FormData) => api('/api/documents/upload', { form: fd }), onSuccess: () => { setMsg('Uploaded.'); qc.invalidateQueries({ queryKey: ['docs'] }) }, onError: (e: any) => setMsg(e.message) })
  return (
    <div className="space-y-6 p-6">
      <h1 className="text-xl font-semibold text-navy">Document Library & Verification</h1>
      <Card>
        <form className="grid gap-3 sm:grid-cols-3" onSubmit={e => { e.preventDefault(); setMsg(''); const fd = new FormData(e.currentTarget); if (!staff) fd.set('private', 'true'); up.mutate(fd); }}>
          <Input name="title" placeholder="Title" required />
          <select name="category" className="h-9 rounded-md border border-line px-2 text-sm">{CATS.map(c => <option key={c}>{c}</option>)}</select>
          <Input name="act_name" placeholder="Act name (e.g. Income-tax Act, 2025)" />
          <Input name="source_url" placeholder="Official source URL" />
          <Input name="effective_from" type="date" title="Effective from" />
          <input name="file" type="file" required accept=".pdf,.docx,.html,.txt,.csv,.xlsx" className="text-sm" />
          {!staff && <p className="text-xs text-slate-500 sm:col-span-3">Your uploads are private to you. Only administrators add to the shared knowledge base.</p>}
          <div className="sm:col-span-3 flex items-center gap-3"><Button disabled={up.isPending}><Upload size={14} />Upload</Button><span className="text-sm text-slate-600">{msg}</span></div>
        </form>
      </Card>
      <div className="overflow-x-auto rounded-lg border border-line">
        <table className="w-full text-left text-sm">
          <thead className="bg-soft text-xs uppercase text-slate-600"><tr>{['Title', 'Category', 'Source', 'Published', 'Effective', 'Last verified', 'Ver.', 'Processing', 'Indexed units', 'Status', ''].map(h => <th key={h} className="px-3 py-2">{h}</th>)}</tr></thead>
          <tbody>{docs.data?.map(d => (
            <tr key={d.version_id} className="border-t border-line">
              <td className="px-3 py-2 font-medium">{d.title}{d.private && <Badge tone="blue">private</Badge>}</td><td className="px-3">{d.category}</td>
              <td className="px-3">{d.source_url ? <a className="text-brand underline" href={d.source_url} target="_blank" rel="noreferrer noopener">{d.source}</a> : d.source}</td>
              <td className="px-3">{fmt(d.publication_date)}</td><td className="px-3">{fmt(d.effective_date)}</td><td className="px-3">{fmt(d.last_verified)}</td>
              <td className="px-3">v{d.version}</td><td className="px-3">{d.processing_status}</td><td className="px-3">{d.indexed_sections}</td>
              <td className="px-3"><Badge tone={tone(d.verification_status)}>{d.verification_status}</Badge></td>
              <td className="px-3 whitespace-nowrap">{staff && d.verification_status === 'pending' && <>
                <Button size="sm" variant="outline" onClick={() => review.mutate({ id: d.version_id, a: 'approve' })}><Check size={12} />Approve</Button>{' '}
                <Button size="sm" variant="ghost" onClick={() => review.mutate({ id: d.version_id, a: 'reject' })}><X size={12} /></Button></>}</td>
            </tr>))}
            {docs.data?.length === 0 && <tr><td colSpan={11} className="px-3 py-6 text-center text-slate-500">No documents yet.</td></tr>}</tbody>
        </table></div>
    </div>)
}

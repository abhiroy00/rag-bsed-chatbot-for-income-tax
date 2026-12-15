import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import { useAuth } from '../auth'
import { Button } from '../components/ui/button'
import { Badge, Card, Input } from '../components/ui/card'

export default function Settings() {
  const { user } = useAuth(); const sup = user?.role === 'super_admin'; const qc = useQueryClient()
  const s = useQuery({ queryKey: ['settings'], queryFn: () => api<any>('/api/admin/settings') })
  const cfgs = useQuery({ queryKey: ['taxcfg'], queryFn: () => api<any[]>('/api/admin/tax-configs') })
  const [form, setForm] = useState({ tax_year: '', source_reference: '', config: '' }); const [msg, setMsg] = useState('')
  const add = useMutation({ mutationFn: () => api('/api/admin/tax-configs', { body: { tax_year: form.tax_year, source_reference: form.source_reference, config: JSON.parse(form.config), verified: false } }),
    onSuccess: () => { setMsg('Saved as UNVERIFIED. A super admin must verify it against the official source.'); qc.invalidateQueries({ queryKey: ['taxcfg'] }) }, onError: (e: any) => setMsg(e.message) })
  const verify = useMutation({ mutationFn: (id: string) => api(`/api/admin/tax-configs/${id}/verify`, { method: 'POST', body: {} }), onSuccess: () => qc.invalidateQueries({ queryKey: ['taxcfg'] }) })
  const d = s.data
  return (
    <div className="space-y-6 p-6"><h1 className="text-xl font-semibold text-navy">System Settings</h1>
      {d && <Card className="grid gap-x-8 gap-y-1 text-sm sm:grid-cols-2">
        <div><b>Environment:</b> {d.env}</div><div><b>LLM provider:</b> {d.llm.provider} ({d.llm.model})</div>
        <div><b>Base URL:</b> {d.llm.base_url}</div><div><b>API key set:</b> {String(d.llm.api_key_set)}</div>
        <div><b>Timeout / retries:</b> {d.llm.timeout_s}s / {d.llm.max_retries}</div><div><b>Embedding model:</b> {d.embedding_model}</div>
        <div><b>Min relevance:</b> {d.rag.min_relevance}</div><div><b>Max upload:</b> {d.limits.max_upload_mb} MB</div>
        {d.jwt_secret_is_default && <div className="text-red-600 sm:col-span-2">⚠ JWT secret is the default – set JWT_SECRET before production.</div>}
        <p className="text-xs text-slate-500 sm:col-span-2">Settings come from environment variables (.env); edit them there and restart the API.</p></Card>}
      <Card><h2 className="mb-2 font-semibold">Tax configurations</h2>
        <p className="mb-3 text-xs text-slate-500">Slabs, rebate, surcharge, cess and capital-gains rates must be copied from the official Act / Finance Act. Use the template in <code>backend/app/tax/configs/TEMPLATE.json</code>. Unverified configurations are never used by the calculator.</p>
        <table className="mb-4 w-full text-sm"><tbody>{cfgs.data?.map(c => <tr key={c.id} className="border-t border-line"><td className="py-1">{c.tax_year} v{c.version}</td><td>{c.verified ? <Badge tone="green">verified</Badge> : <Badge tone="amber">unverified</Badge>}</td><td className="text-xs text-slate-500">{c.source_reference}</td>
          <td>{sup && !c.verified && <Button size="sm" variant="outline" onClick={() => verify.mutate(c.id)}>Verify</Button>}</td></tr>)}</tbody></table>
        <form className="space-y-2" onSubmit={e => { e.preventDefault(); setMsg(''); try { JSON.parse(form.config) } catch { setMsg('Config is not valid JSON'); return }; add.mutate() }}>
          <div className="flex gap-2"><Input className="w-32" placeholder="2026-27" required value={form.tax_year} onChange={e => setForm({ ...form, tax_year: e.target.value })} />
            <Input placeholder="Official source reference (Act section / notification URL)" required value={form.source_reference} onChange={e => setForm({ ...form, source_reference: e.target.value })} /></div>
          <textarea required rows={8} className="w-full rounded-md border border-line p-2 font-mono text-xs" placeholder='{"cess_rate": ..., "regimes": {...}, ...} (JSON per TEMPLATE.json)' value={form.config} onChange={e => setForm({ ...form, config: e.target.value })} />
          <div className="flex items-center gap-3"><Button disabled={!sup}>Save as unverified</Button>{!sup && <span className="text-xs text-slate-500">Super admin only</span>}<span className="text-sm">{msg}</span></div></form></Card>
    </div>)
}

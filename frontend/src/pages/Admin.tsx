import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import { useAuth } from '../auth'
import { Badge, Card } from '../components/ui/card'

export default function Admin() {
  const { user } = useAuth(); const qc = useQueryClient(); const sup = user?.role === 'super_admin'
  const users = useQuery({ queryKey: ['users'], queryFn: () => api<any[]>('/api/admin/users') })
  const jobs = useQuery({ queryKey: ['jobs'], queryFn: () => api<any[]>('/api/ingestion/jobs') })
  const stats = useQuery({ queryKey: ['stats'], queryFn: () => api<any>('/api/admin/analytics'), enabled: sup })
  const logs = useQuery({ queryKey: ['logs'], queryFn: () => api<any[]>('/api/admin/audit-logs'), enabled: sup })
  const upd = useMutation({ mutationFn: (v: { id: string; body: object }) => api(`/api/admin/users/${v.id}`, { method: 'PATCH', body: v.body }), onSuccess: () => qc.invalidateQueries({ queryKey: ['users'] }) })
  return (
    <div className="space-y-6 p-6">
      <h1 className="text-xl font-semibold text-navy">Admin</h1>
      {stats.data && <div className="grid gap-4 sm:grid-cols-4">{[['Users', stats.data.users], ['Questions (30d)', stats.data.usage_30d.chat ?? 0], ['👍', stats.data.feedback.up], ['👎', stats.data.feedback.down]].map(([l, v]) => <Card key={l as string}><div className="text-2xl font-semibold text-navy">{v}</div><div className="text-sm text-slate-500">{l}</div></Card>)}</div>}
      <Card><h2 className="mb-2 font-semibold">User management</h2><table className="w-full text-sm"><tbody>{users.data?.map(u => (
        <tr key={u.id} className="border-t border-line"><td className="py-2">{u.email}</td>
          <td>{sup ? <select value={u.role} onChange={e => upd.mutate({ id: u.id, body: { role: e.target.value } })} className="rounded border border-line px-1">{['user', 'ca', 'admin', 'super_admin'].map(r => <option key={r}>{r}</option>)}</select> : u.role}</td>
          <td>{u.is_active ? <Badge tone="green">active</Badge> : <Badge tone="red">disabled</Badge>}</td>
          <td>{sup && u.id !== user?.id && <button className="cursor-pointer text-xs text-brand underline" onClick={() => upd.mutate({ id: u.id, body: { is_active: !u.is_active } })}>{u.is_active ? 'Disable' : 'Enable'}</button>}</td></tr>))}</tbody></table></Card>
      <Card><h2 className="mb-2 font-semibold">Ingestion jobs</h2><table className="w-full text-sm"><tbody>{jobs.data?.slice(0, 15).map(j => <tr key={j.id} className="border-t border-line"><td className="py-1">{new Date(j.created_at).toLocaleString('en-IN')}</td><td><Badge tone={j.status.startsWith('done') ? 'green' : j.status === 'failed' ? 'red' : 'amber'}>{j.status}</Badge></td><td className="text-xs text-slate-600">{j.error}</td></tr>)}</tbody></table></Card>
      {sup && <Card><h2 className="mb-2 font-semibold">Audit log</h2><table className="w-full text-xs"><tbody>{logs.data?.slice(0, 50).map((l, i) => <tr key={i} className="border-t border-line"><td className="py-1">{new Date(l.at).toLocaleString('en-IN')}</td><td>{l.action}</td><td className="truncate">{l.target}</td><td>{l.ip}</td></tr>)}</tbody></table></Card>}
    </div>)
}

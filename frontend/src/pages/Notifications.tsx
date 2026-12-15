import { useQuery } from '@tanstack/react-query'
import { ExternalLink } from 'lucide-react'
import { api } from '../lib/api'
import { Badge, Card } from '../components/ui/card'

const fmt = (d?: string | null) => d ? new Date(d).toLocaleDateString('en-IN') : '—'
export default function Notifications() {
  const q = useQuery({ queryKey: ['notif'], queryFn: () => api<any[]>('/api/notifications') })
  return (
    <div className="space-y-3 p-6">
      <h1 className="text-xl font-semibold text-navy">Latest Notifications & Circulars</h1>
      <p className="text-sm text-slate-500">Only documents approved by an administrator are listed. This is not a live feed from government websites.</p>
      {q.data?.length === 0 && <Card className="text-sm text-slate-500">No approved notifications, circulars or FAQs yet.</Card>}
      {q.data?.map((n, i) => <Card key={i} className="flex items-start justify-between gap-4"><div><div className="font-medium">{n.title}</div>
        <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500"><Badge tone="blue">{n.category}</Badge>Published {fmt(n.published)} · Effective {fmt(n.effective_from)} · Verified {fmt(n.verified_at)}</div></div>
        {n.source_url && <a href={n.source_url} target="_blank" rel="noreferrer noopener" className="shrink-0 text-brand"><ExternalLink size={16} /></a>}</Card>)}
    </div>)
}

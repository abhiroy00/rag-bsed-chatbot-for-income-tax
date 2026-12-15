import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../auth'
import { Card } from '../components/ui/card'

export default function Dashboard() {
  const { user } = useAuth()
  const docs = useQuery({ queryKey: ['docs'], queryFn: () => api<any[]>('/api/documents') })
  const convs = useQuery({ queryKey: ['convs'], queryFn: () => api<any[]>('/api/conversations') })
  const n = (s: string) => docs.data?.filter(d => d.verification_status === s).length ?? 0
  const stat = [['Approved documents', n('approved')], ['Pending review', n('pending')], ['Conversations', convs.data?.length ?? 0]]
  return (
    <div className="space-y-6 p-6">
      <div><h1 className="text-xl font-semibold text-navy">Welcome{user?.full_name ? `, ${user.full_name}` : ''}</h1>
        <p className="text-sm text-slate-500">Income-tax research grounded in verified official sources.</p></div>
      <div className="grid gap-4 sm:grid-cols-3">{stat.map(([l, v]) => <Card key={l as string}><div className="text-3xl font-semibold text-navy">{v}</div><div className="text-sm text-slate-500">{l}</div></Card>)}</div>
      {n('approved') === 0 && <Card className="border-amber-200 bg-amber-50 text-sm">The knowledge base has no approved documents yet, so the chat cannot answer legal questions. An administrator must upload and approve the official Act in <Link className="underline" to="/documents">Document Library</Link>.</Card>}
      <Card className="text-xs text-slate-500">Research and information assistant only – not legal or professional advice. Verify against official legislation.</Card>
    </div>)
}

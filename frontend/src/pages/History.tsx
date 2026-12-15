import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { Card } from '../components/ui/card'

export default function History() {
  const q = useQuery({ queryKey: ['convs'], queryFn: () => api<any[]>('/api/conversations') })
  return (
    <div className="space-y-3 p-6"><h1 className="text-xl font-semibold text-navy">Chat History</h1>
      {q.data?.length === 0 && <Card className="text-sm text-slate-500">No conversations yet. <Link className="text-brand underline" to="/chat">Start one</Link>.</Card>}
      {q.data?.map(c => <Link key={c.id} to={`/chat/${c.id}`}><Card className="mb-2 hover:bg-soft"><div className="font-medium">{c.title}</div><div className="text-xs text-slate-500">{new Date(c.created_at).toLocaleString('en-IN')} {c.tax_year ? `· TY ${c.tax_year}` : ''}</div></Card></Link>)}
    </div>)
}

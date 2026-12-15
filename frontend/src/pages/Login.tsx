import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Scale } from 'lucide-react'
import { api, token } from '../lib/api'
import { Button } from '../components/ui/button'
import { Card, Input } from '../components/ui/card'

export default function Login() {
  const nav = useNavigate()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [f, setF] = useState({ email: '', password: '', full_name: '' })
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      const r = await api<{ token: string }>(`/api/auth/${mode}`, { body: mode === 'login' ? { email: f.email, password: f.password } : f })
      token.set(r.token); nav('/'); location.reload()
    } catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }
  return (
    <div className="flex min-h-screen items-center justify-center bg-soft p-4">
      <Card className="w-full max-w-sm space-y-4">
        <div className="flex items-center gap-2 text-navy"><Scale /><h1 className="text-lg font-semibold">TaxResearch AI – India</h1></div>
        <form onSubmit={submit} className="space-y-3">
          {mode === 'register' && <Input placeholder="Full name" value={f.full_name} onChange={e => setF({ ...f, full_name: e.target.value })} />}
          <Input type="email" placeholder="Email" required value={f.email} onChange={e => setF({ ...f, email: e.target.value })} />
          <Input type="password" placeholder={mode === 'register' ? 'Password (min 10 characters)' : 'Password'} required minLength={mode === 'register' ? 10 : 1} value={f.password} onChange={e => setF({ ...f, password: e.target.value })} />
          {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
          <Button className="w-full" disabled={busy}>{mode === 'login' ? 'Sign in' : 'Create account'}</Button>
        </form>
        <button className="cursor-pointer text-xs text-brand" onClick={() => setMode(mode === 'login' ? 'register' : 'login')}>
          {mode === 'login' ? 'New here? Create an account' : 'Have an account? Sign in'}</button>
        <p className="text-xs text-slate-500">Research and information assistant. Not a substitute for a qualified Chartered Accountant.</p>
      </Card>
    </div>)
}

import type { LucideIcon } from 'lucide-react'
import { Navigate, NavLink, Outlet, Route, Routes } from 'react-router-dom'
import { BookOpen, Bell, Calculator, FileText, GitCompare, History as HistoryIcon, LayoutDashboard, LogOut, MessageSquare, Scale, Search, Settings as SettingsIcon, Shield } from 'lucide-react'
import { isStaff, useAuth } from './auth'
import { token } from './lib/api'
import { cn } from './lib/utils'
import Login from './pages/Login'
import Chat from './pages/Chat'
import Documents from './pages/Documents'
import Sections from './pages/Sections'
import TaxCalc from './pages/TaxCalc'
import Dashboard from './pages/Dashboard'
import Admin from './pages/Admin'
import Explorer from './pages/Explorer'
import Compare from './pages/Compare'
import Notifications from './pages/Notifications'
import History from './pages/History'
import Settings from './pages/Settings'

function Layout() {
  const { user, loading, logout } = useAuth()
  if (!token.get()) return <Navigate to="/login" replace />
  if (loading) return <div className="p-10 text-sm text-slate-500">Loading…</div>
  const nav: [string, string, LucideIcon][] = [
    ['/', 'Dashboard', LayoutDashboard], ['/chat', 'AI Tax Chat', MessageSquare], ['/explorer', 'Act Explorer', BookOpen], ['/sections', 'Section Search', Search], ['/compare', 'Old vs New Act', GitCompare], ['/notifications', 'Notifications', Bell], ['/history', 'Chat History', HistoryIcon],
    ['/documents', 'Document Library', FileText], ['/calculator', 'Tax Calculator', Calculator],
    ...(isStaff(user) ? [['/admin', 'Admin', Shield], ['/settings', 'Settings', SettingsIcon]] as [string, string, LucideIcon][] : []),
  ]
  return (
    <div className="flex h-screen">
      <aside className="flex w-60 shrink-0 flex-col border-r border-line bg-soft">
        <div className="flex items-center gap-2 px-5 py-5 text-navy"><Scale size={20} /><span className="font-semibold">TaxResearch&nbsp;AI</span></div>
        <nav className="flex-1 space-y-1 px-3">
          {nav.map(([to, label, Icon]) => (
            <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => cn('flex items-center gap-3 rounded-md px-3 py-2 text-sm', isActive ? 'bg-navy text-white' : 'text-slate-700 hover:bg-white')}>
              <Icon size={16} />{label}</NavLink>))}
        </nav>
        <div className="border-t border-line p-4 text-xs text-slate-600">
          <div className="truncate font-medium">{user?.email}</div><div className="mb-2 capitalize">{user?.role.replace('_', ' ')}</div>
          <button onClick={logout} className="flex cursor-pointer items-center gap-2 text-slate-600 hover:text-navy"><LogOut size={14} />Sign out</button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 overflow-y-auto"><Outlet /></main>
    </div>)
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="chat" element={<Chat />} />
        <Route path="chat/:cid" element={<Chat />} />
        <Route path="sections" element={<Sections />} />
        <Route path="documents" element={<Documents />} />
        <Route path="calculator" element={<TaxCalc />} />
        <Route path="admin" element={<Admin />} />
        <Route path="explorer" element={<Explorer />} />
        <Route path="compare" element={<Compare />} />
        <Route path="notifications" element={<Notifications />} />
        <Route path="history" element={<History />} />
        <Route path="settings" element={<Settings />} />
      </Route>
      <Route path="*" element={<Navigate to="/" />} />
    </Routes>)
}

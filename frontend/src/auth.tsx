import { createContext, useContext } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, token, type User } from './lib/api'

const Ctx = createContext<{ user: User | null; loading: boolean; logout: () => void }>({ user: null, loading: true, logout: () => {} })
export const useAuth = () => useContext(Ctx)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({ queryKey: ['me'], queryFn: () => api<User>('/api/auth/me'), enabled: !!token.get(), retry: false })
  const logout = () => { token.clear(); qc.clear(); location.href = '/login' }
  return <Ctx.Provider value={{ user: data ?? null, loading: isLoading && !!token.get(), logout }}>{children}</Ctx.Provider>
}
export const isStaff = (u: User | null) => u?.role === 'admin' || u?.role === 'super_admin'

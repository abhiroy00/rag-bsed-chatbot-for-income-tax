import { cn } from '../../lib/utils'
export const Card = ({ className, ...p }: React.HTMLAttributes<HTMLDivElement>) => <div className={cn('rounded-lg border border-line bg-white p-5', className)} {...p} />
export const Input = ({ className, ...p }: React.InputHTMLAttributes<HTMLInputElement>) => <input className={cn('h-9 w-full rounded-md border border-line px-3 text-sm outline-none focus:border-brand', className)} {...p} />
export const Badge = ({ tone = 'gray', children }: { tone?: 'gray' | 'green' | 'amber' | 'red' | 'blue'; children: React.ReactNode }) => {
  const t = { gray: 'bg-slate-100 text-slate-700', green: 'bg-emerald-50 text-emerald-700', amber: 'bg-amber-50 text-amber-700', red: 'bg-red-50 text-red-700', blue: 'bg-blue-50 text-brand' }[tone]
  return <span className={cn('rounded px-2 py-0.5 text-xs font-medium', t)}>{children}</span>
}

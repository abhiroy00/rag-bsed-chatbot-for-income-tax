import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '../../lib/utils'
const v = cva('inline-flex items-center justify-center gap-2 rounded-md text-sm font-medium transition disabled:opacity-50 disabled:pointer-events-none cursor-pointer', {
  variants: { variant: { default: 'bg-navy text-white hover:bg-brand', outline: 'border border-line bg-white hover:bg-soft', ghost: 'hover:bg-soft', danger: 'bg-red-600 text-white hover:bg-red-700' },
    size: { default: 'h-9 px-4', sm: 'h-8 px-3 text-xs', icon: 'h-8 w-8' } },
  defaultVariants: { variant: 'default', size: 'default' } })
export function Button({ className, variant, size, ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof v>) {
  return <button className={cn(v({ variant, size }), className)} {...p} />
}

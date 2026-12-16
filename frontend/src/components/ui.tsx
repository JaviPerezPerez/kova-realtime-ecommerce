import { Loader2, Star, X } from 'lucide-react'
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from 'react'
import { useDialog } from '@/hooks/useDialog'
import { statusLabel } from '@/lib/format'
import type { Availability, OrderStatus } from '@/types/api'

const variants = {
  primary: 'bg-ink text-paper hover:opacity-85',
  signal: 'bg-signal text-on-signal hover:opacity-90',
  outline: 'border border-line bg-transparent hover:border-ink',
  ghost: 'hover:bg-sunken',
}
const sizes = { sm: 'h-8 px-3.5 text-xs', md: 'h-10 px-5 text-sm', lg: 'h-12 px-7 text-sm' }

export const buttonClass = (variant: keyof typeof variants = 'primary', size: keyof typeof sizes = 'md') =>
  `inline-flex items-center justify-center gap-2 rounded-full font-medium transition duration-300 ease-out-soft active:scale-[0.98] disabled:pointer-events-none disabled:opacity-40 ${variants[variant]} ${sizes[size]}`

export function Button({
  variant, size, loading, className = '', children, ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof variants; size?: keyof typeof sizes; loading?: boolean }) {
  return (
    <button type="button" {...props} disabled={props.disabled || loading} className={`${buttonClass(variant, size)} ${className}`}>
      {loading && <Loader2 className="size-4 animate-spin" aria-hidden />}
      {children}
    </button>
  )
}

export const fieldClass =
  'h-11 w-full rounded-lg border border-line bg-surface px-3.5 text-sm transition-colors placeholder:text-muted/70 hover:border-muted focus:border-ink focus:outline-none'
export const pillFieldClass =
  'h-9 rounded-full border border-line bg-surface px-3.5 text-xs transition-colors placeholder:text-muted/70 hover:border-muted focus:border-ink focus:outline-none'

export function Field({ label, className = '', ...props }: InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return (
    <label className={`block ${className}`}>
      <span className="eyebrow mb-1.5 block">{label}</span>
      <input {...props} className={fieldClass} />
    </label>
  )
}

export function Select({ label, className = '', children, ...props }: SelectHTMLAttributes<HTMLSelectElement> & { label: string }) {
  return (
    <label className={`block ${className}`}>
      <span className="eyebrow mb-1.5 block">{label}</span>
      <select {...props} className={fieldClass}>{children}</select>
    </label>
  )
}

const availability: Record<Availability, { label: string; dot: string; text: string }> = {
  in_stock: { label: 'En stock', dot: 'bg-ok', text: 'text-ok' },
  low_stock: { label: 'Últimas unidades', dot: 'bg-warn', text: 'text-warn' },
  out_of_stock: { label: 'Agotado', dot: 'bg-danger', text: 'text-danger' },
}

export function StockBadge({ value }: { value: Availability }) {
  const a = availability[value]
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-medium ${a.text}`}>
      <span className={`size-1.5 rounded-full ${a.dot}`} aria-hidden />
      {a.label}
    </span>
  )
}

export function StatusPill({ status }: { status: OrderStatus }) {
  return <span className="inline-flex rounded-full bg-sunken px-2.5 py-1 text-xs font-medium">{statusLabel[status]}</span>
}

export function Stars({ value, className = 'size-3.5' }: { value: number; className?: string }) {
  return (
    <span className="inline-flex gap-0.5" role="img" aria-label={`${value.toLocaleString('es-ES', { maximumFractionDigits: 1 })} de 5`}>
      {[1, 2, 3, 4, 5].map((i) => (
        <Star key={i} aria-hidden className={`${className} ${i <= Math.round(value) ? 'fill-ink' : 'fill-transparent text-muted'}`} />
      ))}
    </span>
  )
}

export function Message({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mx-auto max-w-md px-6 py-28 text-center">
      <h2 className="text-2xl font-medium tracking-tight">{title}</h2>
      {children && <div className="mt-3 flex flex-col items-center gap-6 text-sm text-muted">{children}</div>}
    </div>
  )
}

export const Spinner = () => (
  <div className="grid place-items-center py-28" role="status" aria-label="Cargando">
    <Loader2 className="size-5 animate-spin text-muted" />
  </div>
)

export function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  const ref = useDialog(open)
  return (
    <dialog ref={ref} onClose={onClose} className="m-auto max-h-[90dvh] w-[min(34rem,calc(100vw-2rem))] rounded-2xl border border-line bg-surface p-0 text-ink backdrop:bg-black/40">
      {open && (
        <div className="p-6">
          <div className="mb-6 flex items-center justify-between">
            <h2 className="text-lg font-medium tracking-tight">{title}</h2>
            <button onClick={onClose} aria-label="Cerrar" className="rounded-full p-2 hover:bg-sunken"><X className="size-4" /></button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  )
}

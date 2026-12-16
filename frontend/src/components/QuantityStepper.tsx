import { Minus, Plus } from 'lucide-react'

export function QuantityStepper({ value, max, onChange }: { value: number; max: number; onChange: (v: number) => void }) {
  const btn = 'grid size-9 place-items-center rounded-full transition-colors hover:bg-sunken disabled:pointer-events-none disabled:opacity-30'
  return (
    <div className="inline-flex items-center rounded-full border border-line">
      <button type="button" className={btn} aria-label="Quitar una unidad" disabled={value <= 1} onClick={() => onChange(value - 1)}>
        <Minus className="size-3.5" />
      </button>
      <span className="num w-8 text-center text-sm">{value}</span>
      <button type="button" className={btn} aria-label="Añadir una unidad" disabled={value >= Math.min(max, 99)} onClick={() => onChange(value + 1)}>
        <Plus className="size-3.5" />
      </button>
    </div>
  )
}

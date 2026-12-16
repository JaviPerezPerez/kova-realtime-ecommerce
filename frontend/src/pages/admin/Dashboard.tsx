import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { AlertTriangle } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { Field, Message, Spinner } from '@/components/ui'
import { api, errorMessage } from '@/lib/api'
import { money, statusLabel } from '@/lib/format'
import type { Dashboard, OrderStatus } from '@/types/api'

const monthName = new Intl.DateTimeFormat('es-ES', { month: 'long', timeZone: 'UTC' })
const label = (month: string) => monthName.format(new Date(`${month}-01T00:00:00Z`))

function Kpi({ title, value, note }: { title: string; value: string | number; note?: string }) {
  return (
    <div className="rounded-2xl border border-line bg-surface p-5">
      <p className="eyebrow">{title}</p>
      <p className="num mt-3 text-2xl tracking-tight xl:text-3xl">{value}</p>
      {note && <p className="mt-1 text-xs text-muted">{note}</p>}
    </div>
  )
}

/** Una sola serie: un solo color, sin leyenda, tooltip por barra y tabla equivalente. */
function RevenueChart({ data }: { data: Dashboard['by_month'] }) {
  const max = Math.max(...data.map((m) => m.revenue_cents), 1)
  if (!data.length) return <p className="py-16 text-center text-xs text-muted">Sin ventas en este periodo.</p>
  return (
    <>
      <div className="mt-6 flex h-56 items-end justify-around gap-0.5 border-b border-line">
        {data.map((m) => (
          <div key={m.month} tabIndex={0} aria-label={`${label(m.month)}: ${money(m.revenue_cents)}, ${m.orders} pedidos`}
            className="group relative flex h-full flex-1 items-end justify-center outline-none">
            <div className="relative w-full max-w-14 rounded-t bg-signal transition-[height,opacity] duration-700 ease-out-soft group-hover:opacity-80 group-focus-visible:opacity-80" style={{ height: `${(m.revenue_cents / max) * 82}%` }}>
              <div className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-2 -translate-x-1/2 whitespace-nowrap rounded-lg bg-ink px-3 py-2 text-xs text-paper opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">
                <span className="num block">{money(m.revenue_cents)}</span>
                <span className="opacity-70"><span className="num">{m.orders}</span> pedidos</span>
              </div>
            </div>
          </div>
        ))}
      </div>
      <div className="mt-2 flex justify-around gap-0.5">
        {data.map((m) => <span key={m.month} className="flex-1 truncate text-center text-xs capitalize text-muted">{label(m.month)}</span>)}
      </div>
      <details className="mt-4 text-xs">
        <summary className="cursor-pointer text-muted hover:text-ink">Ver como tabla</summary>
        <table className="mt-3 w-full text-left">
          <thead><tr className="text-muted"><th className="py-1 font-normal">Mes</th><th className="text-right font-normal">Pedidos</th><th className="text-right font-normal">Ingresos</th></tr></thead>
          <tbody>
            {data.map((m) => (
              <tr key={m.month} className="border-t border-line"><td className="py-2 capitalize">{label(m.month)}</td><td className="num text-right">{m.orders}</td><td className="num text-right">{money(m.revenue_cents)}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  )
}

export function DashboardPage() {
  const [range, setRange] = useState({ from: '2025-07-01', to: '2025-09-30' })
  const valid = !!range.from && !!range.to && range.from <= range.to
  const query = useQuery({
    queryKey: ['admin', 'dashboard', range],
    queryFn: () => api.get<Dashboard>(`/admin/dashboard?from=${range.from}&to=${range.to}`),
    enabled: valid,
    placeholderData: keepPreviousData,
  })
  if (query.isError) return <Message title="No se han podido cargar las métricas"><p>{errorMessage(query.error)}</p></Message>
  const d = query.data
  if (!d) return <Spinner />
  const statuses = (Object.keys(statusLabel) as OrderStatus[]).flatMap((s): [OrderStatus, number][] => (d.by_status[s] ? [[s, d.by_status[s]]] : []))
  const statusMax = Math.max(...statuses.map(([, n]) => n), 1)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Desde" type="date" value={range.from} onChange={(e) => setRange({ ...range, from: e.target.value })} />
        <Field label="Hasta" type="date" value={range.to} onChange={(e) => setRange({ ...range, to: e.target.value })} />
        {!valid && <p className="pb-3 text-xs text-danger">Revisa el rango de fechas.</p>}
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Kpi title="Ingresos" value={money(d.revenue_cents)} note={`${d.orders_count} pedidos, sin cancelados`} />
        <Kpi title="Ticket medio" value={money(d.average_order_cents)} />
        <Kpi title="Pedidos del mes" value={d.orders_this_month} note={label(d.to.slice(0, 7))} />
        <Kpi title="Bajo stock" value={d.low_stock.length} note="variantes con menos de 5 unidades" />
      </div>
      <div className="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
        <section className="rounded-2xl border border-line bg-surface p-6">
          <h2 className="text-sm font-medium">Ingresos por mes</h2>
          <RevenueChart data={d.by_month} />
        </section>
        <section className="rounded-2xl border border-line bg-surface p-6">
          <h2 className="text-sm font-medium">Pedidos por estado</h2>
          <ul className="mt-6 space-y-4">
            {statuses.map(([s, n]) => (
              <li key={s}>
                <div className="flex justify-between text-xs"><span>{statusLabel[s]}</span><span className="num">{n}</span></div>
                <div className="mt-1.5 h-1.5"><div className="h-full rounded-r bg-ink" style={{ width: `${Math.max((n / statusMax) * 100, 1.5)}%` }} /></div>
              </li>
            ))}
          </ul>
        </section>
      </div>
      <section className="rounded-2xl border border-line bg-surface p-6">
        <div className="flex items-baseline justify-between">
          <h2 className="text-sm font-medium">Productos con bajo stock</h2>
          <Link to="/admin/productos" className="text-xs text-muted hover:text-ink">Gestionar inventario</Link>
        </div>
        {d.low_stock.length ? (
          <ul className="mt-3 divide-y divide-line">
            {d.low_stock.map((v) => (
              <li key={v.variant_id} className="flex items-center gap-3 py-3 text-sm">
                <AlertTriangle className={`size-4 shrink-0 ${v.stock ? 'text-warn' : 'text-danger'}`} aria-hidden />
                <span className="min-w-0 flex-1 truncate">{v.product_name} <span className="text-muted">· {v.variant_name}</span></span>
                <span className="num hidden text-xs text-muted sm:inline">{v.sku}</span>
                <span className="num w-20 text-right text-xs">{v.stock ? `${v.stock} uds.` : 'Agotado'}</span>
              </li>
            ))}
          </ul>
        ) : <p className="mt-4 text-xs text-muted">Todo el catálogo tiene stock suficiente.</p>}
      </section>
    </div>
  )
}

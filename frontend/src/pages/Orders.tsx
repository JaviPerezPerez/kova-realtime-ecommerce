import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Check, CheckCircle2, Download } from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation } from 'react-router'
import { Button, buttonClass, Message, Spinner, StatusPill } from '@/components/ui'
import { useToast } from '@/features/toast/ToastProvider'
import { api, errorMessage } from '@/lib/api'
import { date, money, statusLabel } from '@/lib/format'
import type { Order, OrderStatus, Page } from '@/types/api'

const FLOW: OrderStatus[] = ['pending', 'confirmed', 'shipped', 'delivered']

function Progress({ status }: { status: OrderStatus }) {
  if (status === 'cancelled') return <p className="text-xs text-muted">Este pedido se canceló.</p>
  const current = FLOW.indexOf(status)
  return (
    <ol className="grid grid-cols-4 gap-2">
      {FLOW.map((s, i) => (
        <li key={s} aria-current={i === current ? 'step' : undefined}>
          <span className={`block h-1 rounded-full transition-colors duration-700 ease-out-soft ${i <= current ? 'bg-signal' : 'bg-sunken'}`} />
          <span className={`mt-2 flex items-center gap-1 text-[11px] ${i <= current ? 'text-ink' : 'text-muted'}`}>
            {i < current && <Check className="size-3" aria-hidden />}{statusLabel[s]}
          </span>
        </li>
      ))}
    </ol>
  )
}

function OrderCard({ order }: { order: Order }) {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const download = async () => {
    setBusy(true)
    try { await api.download(`/orders/${order.id}/invoice`, `kova-${order.order_number}.html`) }
    catch (e) { toast(errorMessage(e), 'error') }
    finally { setBusy(false) }
  }
  return (
    <li className="animate-rise rounded-3xl border border-line bg-surface p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="num text-sm font-medium">{order.order_number}</p>
          <time className="text-xs text-muted" dateTime={order.created_at}>{date(order.created_at)}</time>
        </div>
        <div className="flex items-center gap-3"><StatusPill status={order.status} /><span className="num">{money(order.total_cents)}</span></div>
      </div>
      <div className="my-6"><Progress status={order.status} /></div>
      <details className="group">
        <summary className="cursor-pointer list-none text-xs text-muted hover:text-ink">
          <span className="group-open:hidden">Ver desglose (<span className="num">{order.items.length}</span>)</span><span className="hidden group-open:inline">Ocultar desglose</span>
        </summary>
        <ul className="mt-4 divide-y divide-line border-t border-line text-sm">
          {order.items.map((i) => (
            <li key={i.variant_id} className="flex justify-between gap-4 py-3">
              <span>{i.product_name}<span className="block text-xs text-muted">{i.variant_name} · <span className="num">{i.quantity} × {money(i.unit_price_cents)}</span></span></span>
              <span className="num">{money(i.line_total_cents)}</span>
            </li>
          ))}
          <li className="flex justify-between py-3 text-muted"><span>Envío</span><span className="num">{order.shipping_cents ? money(order.shipping_cents) : 'Gratis'}</span></li>
          <li className="flex justify-between py-3 text-muted"><span>IVA incluido</span><span className="num">{money(order.tax_cents)}</span></li>
        </ul>
        <Button variant="outline" size="sm" className="mt-3" loading={busy} onClick={download}>
          {!busy && <Download className="size-3.5" aria-hidden />} Descargar resumen de compra
        </Button>
      </details>
    </li>
  )
}

export function OrdersPage() {
  const [page, setPage] = useState(1)
  const placed = (useLocation().state as { placed?: string } | null)?.placed
  const orders = useQuery({
    queryKey: ['orders', page],
    queryFn: () => api.get<Page<Order>>(`/orders?page=${page}`),
    placeholderData: keepPreviousData,
  })
  if (orders.isPending) return <Spinner />
  if (orders.isError) return <Message title="No hemos podido cargar tus pedidos"><p>{errorMessage(orders.error)}</p></Message>
  if (orders.data.total === 0) return <Message title="Aún no tienes pedidos"><Link to="/" className={buttonClass()}>Ir a la tienda</Link></Message>

  const pages = Math.ceil(orders.data.total / orders.data.page_size)
  return (
    <div className="mx-auto max-w-3xl px-4 py-14 sm:px-8">
      {placed && (
        <div role="status" className="animate-rise mb-10 flex items-center gap-4 rounded-3xl bg-ink p-6 text-paper">
          <CheckCircle2 className="size-7 shrink-0 text-signal" aria-hidden />
          <div><p className="font-medium">Pedido <span className="num">{placed}</span> recibido</p><p className="mt-0.5 text-xs opacity-70">El estado se actualizará aquí solo, sin recargar la página.</p></div>
        </div>
      )}
      <p className="eyebrow">Cuenta</p>
      <h1 className="mb-8 mt-2 text-3xl font-medium tracking-tight">Mis pedidos</h1>
      <ul className="space-y-4">{orders.data.items.map((o) => <OrderCard key={o.id} order={o} />)}</ul>
      {pages > 1 && (
        <div className="mt-10 flex items-center justify-center gap-4">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
          <span className="num text-xs">{page} / {pages}</span>
          <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Siguiente</Button>
        </div>
      )}
    </div>
  )
}

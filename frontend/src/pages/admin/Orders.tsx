import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Button, Message, Spinner, StatusPill } from '@/components/ui'
import { useToast } from '@/features/toast/ToastProvider'
import { api, errorMessage } from '@/lib/api'
import { date, money, statusLabel } from '@/lib/format'
import type { Order, OrderStatus, Page } from '@/types/api'

// Refleja la máquina de estados de transition_order; quien la impone es la base de datos.
const next: Record<OrderStatus, { to: OrderStatus; label: string }[]> = {
  pending: [{ to: 'confirmed', label: 'Confirmar' }, { to: 'cancelled', label: 'Cancelar' }],
  confirmed: [{ to: 'shipped', label: 'Marcar enviado' }, { to: 'cancelled', label: 'Cancelar' }],
  shipped: [{ to: 'delivered', label: 'Marcar entregado' }],
  delivered: [],
  cancelled: [],
}
const filters: (OrderStatus | null)[] = [null, 'pending', 'confirmed', 'shipped', 'delivered', 'cancelled']

export function AdminOrdersPage() {
  const qc = useQueryClient()
  const toast = useToast()
  const [status, setStatus] = useState<OrderStatus | null>(null)
  const [page, setPage] = useState(1)
  const orders = useQuery({
    queryKey: ['admin', 'orders', status, page],
    queryFn: () => api.get<Page<Order>>(`/admin/orders?page=${page}${status ? `&status=${status}` : ''}`),
    placeholderData: keepPreviousData,
  })
  const change = useMutation({
    mutationFn: ({ id, to }: { id: string; to: OrderStatus }) => api.patch(`/admin/orders/${id}/status`, { status: to }),
    onSuccess: () => {
      toast('Estado actualizado')
      for (const key of ['admin', 'orders']) void qc.invalidateQueries({ queryKey: [key] })
    },
    onError: (e) => toast(errorMessage(e), 'error'),
  })

  if (orders.isPending) return <Spinner />
  if (orders.isError) return <Message title="No se han podido cargar los pedidos"><p>{errorMessage(orders.error)}</p></Message>
  const pages = Math.ceil(orders.data.total / orders.data.page_size)

  return (
    <>
      <div className="mb-5 flex gap-2 overflow-x-auto">
        {filters.map((s) => (
          <button key={s ?? 'all'} onClick={() => { setStatus(s); setPage(1) }}
            className={`h-9 shrink-0 rounded-full px-4 text-xs font-medium transition-colors ${status === s ? 'bg-ink text-paper' : 'border border-line hover:border-ink'}`}>
            {s ? statusLabel[s] : 'Todos'}
          </button>
        ))}
      </div>
      {orders.data.items.length === 0 ? <Message title="No hay pedidos con este filtro" /> : (
        <ul className="divide-y divide-line rounded-2xl border border-line bg-surface">
          {orders.data.items.map((o) => (
            <li key={o.id} className="flex flex-wrap items-center gap-x-5 gap-y-3 p-4 sm:px-5">
              <div className="w-24"><p className="num text-sm">{o.order_number}</p><time className="text-[11px] text-muted" dateTime={o.created_at}>{date(o.created_at)}</time></div>
              <div className="min-w-40 flex-1">
                <p className="text-sm">{o.shipping_address.full_name}</p>
                <p className="text-xs text-muted">{o.items.map((i) => `${i.quantity}× ${i.product_name}`).join(', ')}</p>
              </div>
              <span className="num w-24 text-right text-sm">{money(o.total_cents)}</span>
              <span className="w-24"><StatusPill status={o.status} /></span>
              <div className="flex min-w-60 justify-end gap-2">
                {next[o.status].map((a) => (
                  <Button key={a.to} size="sm" variant={a.to === 'cancelled' ? 'ghost' : 'outline'}
                    loading={change.isPending && change.variables?.id === o.id && change.variables.to === a.to}
                    disabled={change.isPending}
                    onClick={() => (a.to !== 'cancelled' || window.confirm(`¿Cancelar ${o.order_number}? Se repondrá el stock.`)) && change.mutate({ id: o.id, to: a.to })}>
                    {a.label}
                  </Button>
                ))}
              </div>
            </li>
          ))}
        </ul>
      )}
      {pages > 1 && (
        <div className="mt-8 flex items-center justify-center gap-4">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
          <span className="num text-xs">{page} / {pages}</span>
          <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Siguiente</Button>
        </div>
      )}
    </>
  )
}

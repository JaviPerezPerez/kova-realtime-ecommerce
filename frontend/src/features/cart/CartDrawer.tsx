import { AlertTriangle, ShoppingBag, Trash2, X } from 'lucide-react'
import { Link } from 'react-router'
import { QuantityStepper } from '@/components/QuantityStepper'
import { Button, buttonClass } from '@/components/ui'
import { useDialog } from '@/hooks/useDialog'
import { money } from '@/lib/format'
import { useCart } from './CartProvider'

export function CartDrawer() {
  const { lines, subtotal, count, open, setOpen, setQuantity, remove } = useCart()
  const ref = useDialog(open)
  const close = () => setOpen(false)
  const blocked = lines.some((l) => l.quantity > l.stock)

  return (
    <dialog ref={ref} onClose={close} onClick={(e) => e.target === e.currentTarget && close()} aria-label="Carrito"
      className="my-0 ml-auto mr-0 h-dvh max-h-dvh w-full max-w-md translate-x-full border-l border-line bg-surface p-0 text-ink transition-[translate,overlay,display] transition-discrete duration-500 ease-out-soft backdrop:bg-black/0 backdrop:transition-colors backdrop:duration-500 open:translate-x-0 open:backdrop:bg-black/35 starting:open:translate-x-full">
      <div className="flex h-full flex-col">
        <div className="flex h-16 items-center justify-between border-b border-line px-6">
          <h2 className="font-medium tracking-tight">Carrito <span className="num ml-1 text-xs text-muted">{count}</span></h2>
          <button onClick={close} aria-label="Cerrar carrito" className="rounded-full p-2 hover:bg-sunken"><X className="size-4" /></button>
        </div>

        {lines.length === 0 ? (
          <div className="flex flex-1 flex-col items-center justify-center gap-4 text-sm text-muted">
            <ShoppingBag className="size-8 stroke-1" aria-hidden />
            Tu carrito está vacío
          </div>
        ) : (
          <>
            <ul className="flex-1 divide-y divide-line overflow-y-auto px-6">
              {lines.map((l) => (
                <li key={l.variant_id} className="py-5">
                  <div className="flex gap-4">
                    {l.image_url && <img src={l.image_url} alt="" className="size-20 rounded-xl object-cover" />}
                    <div className="min-w-0 flex-1">
                      <div className="flex justify-between gap-3">
                        <Link to={`/producto/${l.product_slug}`} onClick={close} className="truncate text-sm font-medium hover:underline">{l.product_name}</Link>
                        <span className="num text-sm">{money(l.unit_price_cents * l.quantity)}</span>
                      </div>
                      <p className="mt-0.5 text-xs text-muted">{l.variant_name}</p>
                      <div className="mt-3 flex items-center justify-between">
                        <QuantityStepper value={l.quantity} max={l.stock} onChange={(q) => setQuantity(l.variant_id, q)} />
                        <button onClick={() => remove(l.variant_id)} aria-label={`Eliminar ${l.product_name}`} className="rounded-full p-2 text-muted hover:bg-sunken hover:text-ink"><Trash2 className="size-4" /></button>
                      </div>
                    </div>
                  </div>
                  {l.quantity > l.stock && (
                    <div role="alert" className="animate-rise mt-3 flex items-center gap-2.5 rounded-xl bg-sunken px-3 py-2.5 text-xs">
                      <AlertTriangle className="size-4 shrink-0 text-warn" aria-hidden />
                      <span className="flex-1">{l.stock === 0 ? 'Se ha agotado mientras lo tenías en el carrito.' : <>{l.stock === 1 ? 'Solo queda' : 'Solo quedan'} <span className="num">{l.stock}</span>. Alguien se te ha adelantado.</>}</span>
                      <Button size="sm" variant="outline" onClick={() => (l.stock === 0 ? remove(l.variant_id) : setQuantity(l.variant_id, l.stock))}>
                        {l.stock === 0 ? 'Quitar' : 'Ajustar'}
                      </Button>
                    </div>
                  )}
                </li>
              ))}
            </ul>
            <div className="border-t border-line p-6">
              <div className="flex items-baseline justify-between">
                <span className="text-sm text-muted">Subtotal</span>
                <span className="num text-lg">{money(subtotal)}</span>
              </div>
              <p className="mt-1 text-xs text-muted">IVA incluido. El envío se calcula en el siguiente paso.</p>
              {blocked ? (
                <Button size="lg" className="mt-5 w-full" disabled>Revisa las unidades disponibles</Button>
              ) : (
                <Link to="/checkout" onClick={close} className={`${buttonClass('primary', 'lg')} mt-5 w-full`}>Tramitar pedido</Link>
              )}
            </div>
          </>
        )}
      </div>
    </dialog>
  )
}

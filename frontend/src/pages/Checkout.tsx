import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, CreditCard, Lock } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { Button, buttonClass, Field, Message, Select, Spinner } from '@/components/ui'
import { useCart } from '@/features/cart/CartProvider'
import { useToast } from '@/features/toast/ToastProvider'
import { api, ApiError, errorMessage } from '@/lib/api'
import { money } from '@/lib/format'
import type { Address, Order, Quote, ShippingMethod } from '@/types/api'

const STEPS = ['Dirección', 'Envío', 'Pago', 'Resumen'] as const

const declineReasons: Record<string, string> = {
  card_declined: 'El banco ha rechazado la tarjeta.',
  insufficient_funds: 'La tarjeta no tiene fondos suficientes.',
  test_cards_only: 'Esto es una demo: usa una de las tarjetas de prueba.',
}

const emptyAddress: Address = { full_name: '', line1: '', line2: '', city: '', province: '', postal_code: '', country: 'ES', phone: '' }

function clean(a: Address): Address {
  return Object.fromEntries(Object.entries(a).filter(([, v]) => v.trim())) as unknown as Address
}

export function CheckoutPage() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const toast = useToast()
  const { lines, loading } = useCart()
  const [step, setStep] = useState(0)
  const [address, setAddress] = useState(emptyAddress)
  const [method, setMethod] = useState('standard')
  const [card, setCard] = useState({ number: '', expiry: '', cvc: '' })
  const [error, setError] = useState<string | null>(null)
  // Una clave por intento de compra: los reintentos la reutilizan y no pueden duplicar el pedido.
  const idempotencyKey = useRef(crypto.randomUUID())
  const completed = useRef(false)

  const methods = useQuery({ queryKey: ['shipping-methods'], queryFn: () => api.get<ShippingMethod[]>('/shipping-methods'), staleTime: 300_000 })
  const hasItems = lines.length > 0
  const quote = useQuery({
    queryKey: ['quote', method, lines.map((l) => `${l.variant_id}:${l.quantity}:${l.stock}`).join()],
    queryFn: () => api.post<Quote>('/checkout/quote', { shipping_method: method }),
    enabled: hasItems && step >= 1,
  })

  const pay = useMutation({
    mutationFn: (total: number) => {
      const [month = '', year = ''] = card.expiry.split('/')
      return api.post<Order>('/checkout', {
        idempotency_key: idempotencyKey.current,
        shipping_method: method,
        shipping_address: clean(address),
        card: { number: card.number, exp_month: Number(month), exp_year: 2000 + Number(year), cvc: card.cvc },
        expected_total_cents: total,
      })
    },
    onSuccess: (order) => {
      completed.current = true
      setCard({ number: '', expiry: '', cvc: '' })
      for (const key of ['cart', 'orders', 'products', 'product', 'quote']) void qc.invalidateQueries({ queryKey: [key] })
      void navigate('/pedidos', { replace: true, state: { placed: order.order_number } })
    },
    onError: (e) => {
      if (!(e instanceof ApiError)) return setError(errorMessage(e))
      const details = e.details as { reason?: string; field?: string } | null
      if (e.code === 'payment_declined') {
        setStep(2)
        setError(declineReasons[details?.reason ?? ''] ?? e.message)
      } else if (e.code === 'unprocessable' && details?.field) {
        setStep(2)
        setError(e.message)
      } else if (e.code === 'insufficient_stock') {
        setError('Alguien se ha llevado alguna unidad mientras pagabas. No se te ha cobrado nada: revisa tu carrito.')
        void qc.invalidateQueries({ queryKey: ['cart'] })
      } else if (e.code === 'total_changed') {
        setError('El total ha cambiado desde que abriste esta página. Revisa el nuevo importe antes de confirmar.')
        void qc.invalidateQueries({ queryKey: ['cart'] })
        void quote.refetch()
      } else {
        setError(e.message)
      }
      toast('No se ha podido completar el pedido', 'error')
    },
  })

  if (loading) return <Spinner />
  if (!hasItems && !completed.current) {
    return <Message title="Tu carrito está vacío"><Link to="/" className={buttonClass()}>Ir a la tienda</Link></Message>
  }

  const next = (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    if (step < 3) setStep(step + 1)
    else if (quote.data) pay.mutate(quote.data.total_cents)
  }

  const field = (key: keyof Address, label: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}, className = '') => (
    <Field label={label} className={className} value={address[key] ?? ''} onChange={(e) => setAddress({ ...address, [key]: e.target.value })} {...props} />
  )
  const short = lines.some((l) => l.quantity > l.stock)

  return (
    <div className="mx-auto grid max-w-6xl gap-12 px-4 py-12 sm:px-8 lg:grid-cols-[1.4fr_1fr] lg:gap-20">
      <div>
        <ol className="flex gap-2">
          {STEPS.map((label, i) => (
            <li key={label} className="flex-1">
              <button type="button" disabled={i >= step || pay.isPending} onClick={() => { setStep(i); setError(null) }} aria-current={i === step ? 'step' : undefined}
                className="w-full text-left disabled:cursor-default">
                <span className={`block h-0.5 rounded-full transition-colors duration-500 ${i <= step ? 'bg-ink' : 'bg-line'}`} />
                <span className={`eyebrow mt-2.5 flex items-center gap-1.5 ${i === step ? '!text-ink' : ''}`}>
                  {i < step ? <Check className="size-3" /> : <span>0{i + 1}</span>}<span className="hidden sm:inline">{label}</span>
                </span>
              </button>
            </li>
          ))}
        </ol>

        <form key={step} onSubmit={next} className="animate-rise mt-10">
          <h1 className="mb-8 text-3xl font-medium tracking-tight">{['¿Dónde lo enviamos?', '¿Cómo lo enviamos?', 'Pago', 'Revisa y confirma'][step]}</h1>

          {step === 0 && (
            <div className="grid grid-cols-2 gap-4">
              {field('full_name', 'Nombre y apellidos', { required: true, minLength: 2, autoComplete: 'name' }, 'col-span-2')}
              {field('line1', 'Dirección', { required: true, minLength: 3, autoComplete: 'address-line1' }, 'col-span-2')}
              {field('line2', 'Piso, puerta (opcional)', { autoComplete: 'address-line2' }, 'col-span-2')}
              {field('postal_code', 'Código postal', { required: true, minLength: 3, maxLength: 12, pattern: '[A-Za-z0-9 \\-]+', autoComplete: 'postal-code' })}
              {field('city', 'Ciudad', { required: true, autoComplete: 'address-level2' })}
              {field('province', 'Provincia (opcional)', { autoComplete: 'address-level1' })}
              <Select label="País" value={address.country} onChange={(e) => setAddress({ ...address, country: e.target.value })}>
                <option value="ES">España</option><option value="PT">Portugal</option><option value="FR">Francia</option><option value="DE">Alemania</option><option value="IT">Italia</option>
              </Select>
              {field('phone', 'Teléfono (opcional)', { type: 'tel', maxLength: 30, autoComplete: 'tel' }, 'col-span-2')}
            </div>
          )}

          {step === 1 && (
            <fieldset className="space-y-3">
              <legend className="sr-only">Método de envío</legend>
              {methods.data?.map((m) => (
                <label key={m.code} className={`flex cursor-pointer items-center gap-4 rounded-2xl border p-5 transition-colors ${method === m.code ? 'border-ink bg-surface' : 'border-line hover:border-muted'}`}>
                  <input type="radio" name="shipping" value={m.code} checked={method === m.code} onChange={() => setMethod(m.code)} className="accent-[var(--signal)]" />
                  <span className="flex-1">
                    <span className="block text-sm font-medium">{m.name}</span>
                    <span className="block text-xs text-muted"><span className="num">{m.min_days}–{m.max_days}</span> días{m.free_over_cents !== null && <> · gratis desde <span className="num">{money(m.free_over_cents)}</span></>}</span>
                  </span>
                  <span className="num text-sm">{m.price_cents ? money(m.price_cents) : 'Gratis'}</span>
                </label>
              ))}
            </fieldset>
          )}

          {step === 2 && (
            <div>
              <div className="grid grid-cols-2 gap-4">
                <Field label="Número de tarjeta" className="col-span-2" required inputMode="numeric" autoComplete="off" placeholder="4242 4242 4242 4242" maxLength={23}
                  value={card.number} onChange={(e) => setCard({ ...card, number: e.target.value.replace(/\D/g, '').slice(0, 19).replace(/(.{4})(?=.)/g, '$1 ') })} />
                <Field label="Caducidad" required inputMode="numeric" autoComplete="off" placeholder="MM/AA" pattern="(0[1-9]|1[0-2])/[0-9]{2}" maxLength={5}
                  value={card.expiry} onChange={(e) => setCard({ ...card, expiry: e.target.value.replace(/\D/g, '').slice(0, 4).replace(/(\d{2})(?=\d)/, '$1/') })} />
                <Field label="CVC" required inputMode="numeric" autoComplete="off" placeholder="123" pattern="[0-9]{3,4}" maxLength={4}
                  value={card.cvc} onChange={(e) => setCard({ ...card, cvc: e.target.value.replace(/\D/g, '') })} />
              </div>
              <div className="mt-6 rounded-2xl bg-sunken p-5 text-xs">
                <p className="flex items-center gap-2 font-medium"><CreditCard className="size-4" aria-hidden /> Tarjetas de prueba</p>
                <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-5 gap-y-1.5 text-muted">
                  <dt className="num text-ink">4242 4242 4242 4242</dt><dd>Pago aprobado</dd>
                  <dt className="num text-ink">4000 0000 0000 0002</dt><dd>Tarjeta rechazada</dd>
                  <dt className="num text-ink">4000 0000 0000 9995</dt><dd>Fondos insuficientes</dd>
                </dl>
                <p className="mt-3 text-muted">Cualquier fecha futura y cualquier CVC. No se realiza ningún cargo.</p>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="divide-y divide-line border-y border-line text-sm">
              <div className="py-5"><p className="eyebrow mb-2">Envío a</p>{address.full_name}<br />{address.line1}{address.line2 && `, ${address.line2}`}<br /><span className="tabular-nums">{address.postal_code}</span> {address.city}, {address.country}</div>
              <div className="py-5"><p className="eyebrow mb-2">Método</p>{methods.data?.find((m) => m.code === method)?.name}</div>
              <div className="py-5"><p className="eyebrow mb-2">Pago</p>Tarjeta terminada en <span className="num">{card.number.replace(/\s/g, '').slice(-4)}</span></div>
            </div>
          )}

          {error && <p role="alert" className="mt-6 text-sm text-danger">{error}</p>}

          <Button type="submit" size="lg" className="mt-8 w-full sm:w-auto sm:min-w-56" loading={pay.isPending}
            disabled={(step === 1 && !methods.data) || (step === 3 && (!quote.data || quote.isFetching || short))}>
            {step < 3 ? 'Continuar' : <><Lock className="size-4" aria-hidden /> Pagar {quote.data && <span className="num">{money(quote.data.total_cents)}</span>}</>}
          </Button>
          {step === 3 && short && <p className="mt-3 text-xs text-warn">Hay artículos con menos stock del que has pedido. Ajusta el carrito para continuar.</p>}
        </form>
      </div>

      <aside className="h-fit rounded-3xl border border-line bg-surface p-6 lg:sticky lg:top-24">
        <h2 className="eyebrow">Tu pedido</h2>
        <ul className="mt-4 space-y-4">
          {lines.map((l) => (
            <li key={l.variant_id} className="flex items-center gap-3">
              {l.image_url && <img src={l.image_url} alt="" className="size-14 rounded-xl object-cover" />}
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">{l.product_name}</p>
                <p className="text-xs text-muted">{l.variant_name} · <span className="num">×{l.quantity}</span></p>
              </div>
              <span className="num text-sm">{money(l.unit_price_cents * l.quantity)}</span>
            </li>
          ))}
        </ul>
        {quote.data ? (
          <dl className="mt-6 space-y-2 border-t border-line pt-5 text-sm">
            <div className="flex justify-between"><dt className="text-muted">Subtotal</dt><dd className="num">{money(quote.data.subtotal_cents)}</dd></div>
            <div className="flex justify-between"><dt className="text-muted">Envío</dt><dd className="num">{quote.data.shipping_cents ? money(quote.data.shipping_cents) : 'Gratis'}</dd></div>
            <div className="flex items-baseline justify-between border-t border-line pt-4"><dt className="font-medium">Total</dt><dd className="num text-2xl">{money(quote.data.total_cents)}</dd></div>
            <div className="flex justify-between text-xs text-muted"><dt>IVA incluido (<span className="num">{quote.data.tax_rate_bps / 100}</span> %)</dt><dd className="num">{money(quote.data.tax_cents)}</dd></div>
          </dl>
        ) : (
          <p className="mt-6 border-t border-line pt-5 text-xs text-muted">{quote.isError ? errorMessage(quote.error) : 'El total se calcula al elegir el envío.'}</p>
        )}
      </aside>
    </div>
  )
}

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, ArrowLeft, BadgeCheck, Star } from 'lucide-react'
import { useRef, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import { QuantityStepper } from '@/components/QuantityStepper'
import { Button, buttonClass, fieldClass, Message, Spinner, Stars, StockBadge } from '@/components/ui'
import { useAuth } from '@/features/auth/AuthProvider'
import { useCart } from '@/features/cart/CartProvider'
import { useWatchProducts } from '@/features/realtime/RealtimeProvider'
import { useToast } from '@/features/toast/ToastProvider'
import { api, ApiError, errorMessage } from '@/lib/api'
import { date, money } from '@/lib/format'
import type { Product, Review } from '@/types/api'

const optionLabels: Record<string, string> = { color: 'Color', switch: 'Switch', size: 'Tamaño' }

function VariantPicker({ variants, selectedId, onSelect }: { variants: Product['variants']; selectedId: string; onSelect: (id: string) => void }) {
  const selected = variants.find((v) => v.id === selectedId)!
  const keys = [...new Set(variants.flatMap((v) => Object.keys(v.options)))]

  // Elige la variante con ese valor que más opciones conserve de la selección actual.
  const pick = (key: string, value: string) => {
    const score = (v: Product['variants'][number]) => keys.filter((k) => v.options[k] === selected.options[k]).length
    const best = variants.filter((v) => v.options[key] === value).sort((a, b) => score(b) - score(a))[0]
    if (best) onSelect(best.id)
  }

  return (
    <div className="space-y-5">
      {keys.map((key) => (
        <fieldset key={key}>
          <legend className="eyebrow mb-2">{optionLabels[key] ?? key}</legend>
          <div className="flex flex-wrap gap-2">
            {[...new Set(variants.map((v) => v.options[key]).filter((x): x is string => !!x))].map((value) => (
              <button key={value} type="button" aria-pressed={selected.options[key] === value} onClick={() => pick(key, value)}
                className={`h-10 rounded-full px-4 text-sm transition duration-300 ease-out-soft ${selected.options[key] === value ? 'bg-ink text-paper' : 'border border-line hover:border-ink'}`}>
                {value}
              </button>
            ))}
          </div>
        </fieldset>
      ))}
    </div>
  )
}

function Gallery({ images, name }: { images: string[]; name: string }) {
  const [index, setIndex] = useState(0)
  const current = images[index] ?? images[0]
  return (
    <div>
      <div className="aspect-square overflow-hidden rounded-3xl bg-sunken">
        {current && <img key={current} src={current} alt={name} className="animate-rise size-full object-cover dark:brightness-90" />}
      </div>
      {images.length > 1 && (
        <div className="mt-3 flex gap-3">
          {images.map((src, i) => (
            <button key={src} onClick={() => setIndex(i)} aria-label={`Ver imagen ${i + 1}`} aria-pressed={i === index}
              className={`size-20 overflow-hidden rounded-xl border-2 transition-colors ${i === index ? 'border-ink' : 'border-transparent hover:border-line'}`}>
              <img src={src} alt="" className="size-full object-cover dark:brightness-90" />
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function ReviewForm({ slug }: { slug: string }) {
  const qc = useQueryClient()
  const toast = useToast()
  const [rating, setRating] = useState(5)
  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')
  const submit = useMutation({
    mutationFn: () => api.post(`/products/${slug}/reviews`, { rating, title: title.trim() || null, body }),
    onSuccess: () => {
      toast('Gracias por tu reseña')
      setTitle(''); setBody('')
      void qc.invalidateQueries({ queryKey: ['reviews', slug] })
      void qc.invalidateQueries({ queryKey: ['product', slug] })
    },
    onError: (e) => toast(e instanceof ApiError && e.code === 'already_exists' ? 'Ya has opinado sobre este producto' : errorMessage(e), 'error'),
  })
  return (
    <form className="space-y-3 rounded-2xl border border-line p-5" onSubmit={(e) => { e.preventDefault(); submit.mutate() }}>
      <p className="text-sm font-medium">Escribe una reseña</p>
      <div className="flex gap-1">
        {[1, 2, 3, 4, 5].map((n) => (
          <button key={n} type="button" onClick={() => setRating(n)} aria-label={`${n} estrellas`} aria-pressed={n === rating} className="p-1">
            <Star className={`size-5 transition-colors ${n <= rating ? 'fill-ink' : 'text-muted'}`} />
          </button>
        ))}
      </div>
      <input className={fieldClass} placeholder="Título (opcional)" maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} />
      <textarea className={`${fieldClass} !h-28 py-3`} placeholder="¿Qué te ha parecido?" required maxLength={4000} value={body} onChange={(e) => setBody(e.target.value)} />
      <Button type="submit" loading={submit.isPending} disabled={!body.trim()}>Publicar</Button>
      <p className="text-xs text-muted">Solo pueden opinar quienes han recibido el producto.</p>
    </form>
  )
}

export function ProductPage() {
  const { slug = '' } = useParams()
  return <ProductView key={slug} slug={slug} />
}

function ProductView({ slug }: { slug: string }) {
  const { session } = useAuth()
  const { add, lines } = useCart()
  const location = useLocation()
  const [variantId, setVariantId] = useState<string | null>(null)
  const [quantity, setQuantity] = useState(1)
  const [adding, setAdding] = useState(false)
  const initialId = useRef<string | null>(null)

  const query = useQuery({ queryKey: ['product', slug], queryFn: () => api.get<Product>(`/products/${slug}`) })
  const reviews = useQuery({ queryKey: ['reviews', slug], queryFn: () => api.get<Review[]>(`/products/${slug}/reviews`) })
  const product = query.data
  useWatchProducts(product ? [product.id] : [])

  if (query.isPending) return <Spinner />
  if (!product) {
    return (
      <Message title={query.error instanceof ApiError && query.error.status === 404 ? 'Este producto ya no está disponible' : errorMessage(query.error)}>
        <Link to="/" className={buttonClass('outline')}>Volver a la tienda</Link>
      </Message>
    )
  }

  // Orden estable: entre variantes del mismo precio Postgres puede devolver cualquier orden.
  const active = product.variants
    .filter((v) => v.is_active)
    .sort((a, b) => a.price_cents - b.price_cents || a.sku.localeCompare(b.sku))
  // La preselección se ancla en la primera carga: un evento de stock no debe cambiarla.
  const variant = active.find((v) => v.id === (variantId ?? initialId.current)) ?? active.find((v) => v.stock > 0) ?? active[0]
  initialId.current ??= variant?.id ?? null
  const inCart = lines.find((l) => l.variant_id === variant?.id)?.quantity ?? 0
  const room = variant ? Math.max(variant.stock - inCart, 0) : 0

  return (
    <div className="mx-auto max-w-7xl px-4 pb-24 pt-6 sm:px-8">
      <Link to="/" className="mb-6 inline-flex items-center gap-2 text-xs text-muted hover:text-ink"><ArrowLeft className="size-3.5" /> Tienda</Link>
      <div className="grid gap-10 lg:grid-cols-[1.15fr_1fr] lg:gap-20">
        <Gallery images={product.images} name={product.name} />
        <div className="lg:pt-6">
          <p className="eyebrow">{product.brand}</p>
          <h1 className="mt-2 text-4xl font-medium tracking-[-0.03em] sm:text-5xl">{product.name}</h1>
          {product.tagline && <p className="mt-3 text-lg text-muted">{product.tagline}</p>}
          {product.rating_count > 0 && (
            <a href="#resenas" className="mt-4 flex items-center gap-2 text-xs text-muted">
              <Stars value={product.rating_avg} /> <span className="num">{product.rating_avg.toLocaleString('es-ES', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}</span> · <span className="num">{product.rating_count}</span> reseñas
            </a>
          )}
          {variant ? (
            <div className="mt-8 space-y-7">
              <div className="flex items-baseline justify-between border-y border-line py-5">
                <span className="num text-3xl">{money(variant.price_cents)}</span>
                <span className="text-right" aria-live="polite">
                  <StockBadge value={variant.availability} />
                  <span className="mt-1 block text-xs text-muted">
                    <span key={variant.stock} className="num animate-tick">{variant.stock}</span> {variant.stock === 1 ? 'unidad disponible' : 'unidades disponibles'}
                  </span>
                </span>
              </div>
              {active.length > 1 && <VariantPicker variants={active} selectedId={variant.id} onSelect={(id) => { setVariantId(id); setQuantity(1) }} />}
              {variant.stock > 0 && quantity > room && (
                <div role="alert" className="animate-rise flex items-center gap-2.5 rounded-xl bg-sunken px-4 py-3 text-xs">
                  <AlertTriangle className="size-4 shrink-0 text-warn" aria-hidden />
                  {room === 0
                    ? 'Ya tienes en el carrito todas las unidades disponibles.'
                    : <span>Has seleccionado <span className="num">{quantity}</span>, pero solo puedes añadir <span className="num">{room}</span> más.</span>}
                </div>
              )}
              <div className="flex items-center gap-3">
                <QuantityStepper value={quantity} max={room} onChange={(q) => { setVariantId(variant.id); setQuantity(q) }} />
                {quantity > room && room > 0 ? (
                  <Button size="lg" variant="outline" className="flex-1" onClick={() => setQuantity(room)}>Ajustar a <span className="num">{room}</span></Button>
                ) : (
                  <Button size="lg" className="flex-1" loading={adding} disabled={room === 0}
                    onClick={async () => {
                      setAdding(true)
                      try { await add(product, variant.id, quantity); setQuantity(1) } catch { /* el carrito ya muestra el error */ } finally { setAdding(false) }
                    }}>
                    {variant.stock === 0 ? 'Agotado' : 'Añadir al carrito'}
                  </Button>
                )}
              </div>
            </div>
          ) : <p className="mt-8 text-sm text-muted">No hay variantes disponibles ahora mismo.</p>}
          <p className="mt-10 text-sm leading-relaxed">{product.description}</p>
          <h2 className="eyebrow mt-10">Especificaciones</h2>
          <dl className="mt-3 divide-y divide-line border-t border-line">
            {Object.entries(product.specs).map(([k, v]) => (
              <div key={k} className="grid grid-cols-[9rem_1fr] gap-4 py-3 text-sm">
                <dt className="text-muted">{k}</dt><dd className="tabular-nums">{v}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>

      <section id="resenas" className="mt-24 grid gap-10 border-t border-line pt-12 lg:grid-cols-[1fr_2fr]">
        <div>
          <h2 className="text-2xl font-medium tracking-tight">Reseñas</h2>
          <div className="mt-6">
            {session ? <ReviewForm slug={slug} /> : (
              <p className="text-sm text-muted"><Link className="text-ink underline" to="/acceso" state={{ from: location.pathname }}>Inicia sesión</Link> para opinar sobre un producto que hayas recibido.</p>
            )}
          </div>
        </div>
        {reviews.data?.length ? (
          <ul className="divide-y divide-line">
            {reviews.data.map((r) => (
              <li key={r.id} className="py-6 first:pt-0">
                <div className="flex items-center justify-between"><Stars value={r.rating} /><time className="num text-xs text-muted" dateTime={r.created_at}>{date(r.created_at)}</time></div>
                {r.title && <h3 className="mt-3 text-sm font-medium">{r.title}</h3>}
                <p className="mt-1.5 text-sm leading-relaxed text-muted">{r.body}</p>
                <p className="mt-3 flex items-center gap-1.5 text-xs">{r.author_name}<span className="inline-flex items-center gap-1 text-ok"><BadgeCheck className="size-3.5" aria-hidden />Compra verificada</span></p>
              </li>
            ))}
          </ul>
        ) : <p className="text-sm text-muted">{reviews.isPending ? 'Cargando reseñas…' : 'Todavía no hay reseñas de este producto.'}</p>}
      </section>
    </div>
  )
}

import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Button, Message, pillFieldClass, Spinner, Stars, StockBadge } from '@/components/ui'
import { useWatchProducts } from '@/features/realtime/RealtimeProvider'
import { useToast } from '@/features/toast/ToastProvider'
import { api, errorMessage } from '@/lib/api'
import { money } from '@/lib/format'
import type { CatalogItem, Category, Page, Sort } from '@/types/api'

const PAGE_SIZE = 24
const FILTER_KEYS = ['q', 'category', 'min_price_cents', 'max_price_cents', 'in_stock', 'min_rating']
const sorts: Record<Sort, string> = {
  relevance: 'Relevancia', price_asc: 'Precio: menor a mayor', price_desc: 'Precio: mayor a menor', newest: 'Novedades',
}

function ProductCard({ p, index }: { p: CatalogItem; index: number }) {
  return (
    <Link to={`/producto/${p.slug}`} className="group animate-rise" style={{ animationDelay: `${Math.min(index, 8) * 35}ms` }}>
      <div className="relative aspect-square overflow-hidden rounded-2xl bg-sunken">
        {p.images[0] && <img src={p.images[0]} alt="" loading={index > 7 ? 'lazy' : undefined} className={`size-full object-cover transition-transform duration-700 ease-out-soft group-hover:scale-[1.035] dark:brightness-90 ${p.total_stock === 0 ? 'opacity-55' : ''}`} />}
      </div>
      <div className="mt-3.5 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <div className="min-w-0">
          <p className="eyebrow">{p.brand}</p>
          <h3 className="mt-1 truncate text-[15px] font-medium tracking-tight">{p.name}</h3>
        </div>
        <p className="num shrink-0 text-sm">{p.min_price_cents !== p.max_price_cents && <span className="font-sans text-xs text-muted">desde </span>}{money(p.min_price_cents)}</p>
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-1">
        <StockBadge value={p.availability} />
        {p.rating_count > 0 && (
          <span className="flex items-center gap-1.5 text-xs text-muted"><Stars value={p.rating_avg} className="size-3" /><span className="num">({p.rating_count})</span></span>
        )}
      </div>
    </Link>
  )
}

function SeedButton() {
  const qc = useQueryClient()
  const toast = useToast()
  const seed = useMutation({
    mutationFn: () => api.post('/demo/seed'),
    onSuccess: () => { toast('Catálogo de demostración cargado'); return qc.invalidateQueries() },
    onError: (e) => toast(errorMessage(e), 'error'),
  })
  return <Button variant="signal" size="lg" loading={seed.isPending} onClick={() => seed.mutate()}>Cargar catálogo y datos de demostración</Button>
}

/** Campo de precio en euros que escribe céntimos en la URL tras una pausa. */
function PriceInput({ label, value, onCommit }: { label: string; value: string | null; onCommit: (cents: string | null) => void }) {
  const external = value ? String(Number(value) / 100) : ''
  const [text, setText] = useState(external)
  const timer = useRef(0)
  useEffect(() => setText(external), [external])
  useEffect(() => () => clearTimeout(timer.current), [])
  return (
    <input type="number" min={0} inputMode="decimal" aria-label={label} placeholder={label} value={text}
      className={`${pillFieldClass} num w-24`}
      onChange={(e) => {
        const next = e.target.value
        setText(next)
        clearTimeout(timer.current)
        timer.current = window.setTimeout(() => {
          const n = Number(next)
          onCommit(next && Number.isFinite(n) && n >= 0 ? String(Math.round(n * 100)) : null)
        }, 450)
      }} />
  )
}

export function CatalogPage() {
  const [params, setParams] = useSearchParams()
  const set = (key: string, value: string | null) =>
    setParams((prev) => {
      const next = new URLSearchParams(prev)
      if (value) next.set(key, value)
      else next.delete(key)
      if (key !== 'page') next.delete('page')
      return next
    }, { replace: true, preventScrollReset: true })

  const query = new URLSearchParams()
  for (const key of [...FILTER_KEYS, 'sort', 'page']) {
    const v = params.get(key)
    if (v) query.set(key, v)
  }
  query.set('page_size', String(PAGE_SIZE))
  const qs = query.toString()

  const categories = useQuery({ queryKey: ['categories'], queryFn: () => api.get<Category[]>('/categories'), staleTime: 300_000 })
  const products = useQuery({
    queryKey: ['products', qs],
    queryFn: () => api.get<Page<CatalogItem>>(`/products?${qs}`),
    placeholderData: keepPreviousData,
  })
  useWatchProducts(products.data?.items.map((p) => p.id) ?? [])

  const q = params.get('q')
  const category = params.get('category')
  const filtered = FILTER_KEYS.some((k) => params.has(k))
  const page = Number(params.get('page') || 1)
  const pages = Math.ceil((products.data?.total ?? 0) / PAGE_SIZE)
  const chip = (on: boolean) =>
    `h-9 shrink-0 rounded-full px-4 text-xs font-medium transition-colors duration-300 ${on ? 'bg-ink text-paper' : 'border border-line hover:border-ink'}`

  return (
    <div className="mx-auto max-w-7xl px-4 pb-24 sm:px-8">
      {!filtered && (
        <section className="animate-rise grid gap-6 py-14 sm:py-24 md:grid-cols-[2fr_1fr] md:items-end">
          <h1 className="text-balance text-4xl font-medium leading-[1.02] tracking-[-0.035em] sm:text-6xl">
            Herramientas para un escritorio <span className="text-signal">bien pensado.</span>
          </h1>
          <p className="max-w-xs text-sm leading-relaxed text-muted md:justify-self-end">
            Teclados, pantallas, sonido y ergonomía. Pocas piezas, elegidas con criterio y con el stock a la vista en tiempo real.
          </p>
        </section>
      )}

      <div className={`space-y-3 border-b border-line pb-5 ${filtered ? 'pt-8' : ''}`}>
        <div className="flex gap-2 overflow-x-auto [scrollbar-width:none]">
          <button className={chip(!category)} onClick={() => set('category', null)}>Todo</button>
          {categories.data?.map((c) => (
            <button key={c.id} className={chip(category === c.slug)} onClick={() => set('category', c.slug)}>{c.name}</button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <PriceInput label="Mín. €" value={params.get('min_price_cents')} onCommit={(v) => set('min_price_cents', v)} />
          <PriceInput label="Máx. €" value={params.get('max_price_cents')} onCommit={(v) => set('max_price_cents', v)} />
          <button className={chip(params.has('in_stock'))} aria-pressed={params.has('in_stock')} onClick={() => set('in_stock', params.has('in_stock') ? null : 'true')}>Solo en stock</button>
          <select aria-label="Valoración mínima" value={params.get('min_rating') ?? ''} onChange={(e) => set('min_rating', e.target.value)} className={pillFieldClass}>
            <option value="">Cualquier valoración</option>
            <option value="3">3 o más</option>
            <option value="4">4 o más</option>
            <option value="4.5">4,5 o más</option>
          </select>
          <select aria-label="Ordenar" value={params.get('sort') ?? 'relevance'} onChange={(e) => set('sort', e.target.value === 'relevance' ? null : e.target.value)} className={`${pillFieldClass} sm:ml-auto`}>
            {Object.entries(sorts).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
          </select>
        </div>
      </div>

      <div className="flex min-h-12 items-center gap-3 text-xs text-muted">
        {products.data && <span><span className="num">{products.data.total}</span> {products.data.total === 1 ? 'producto' : 'productos'}</span>}
        {q && (
          <button onClick={() => set('q', null)} className="inline-flex items-center gap-1.5 rounded-full bg-sunken px-3 py-1 text-ink">
            «{q}» <X className="size-3" aria-label="Quitar búsqueda" />
          </button>
        )}
      </div>

      {products.isPending ? <Spinner /> : products.isError ? (
        <Message title="No hemos podido cargar el catálogo"><p>{errorMessage(products.error)}</p><Button variant="outline" onClick={() => products.refetch()}>Reintentar</Button></Message>
      ) : products.data.total === 0 ? (
        filtered ? (
          <Message title="Nada coincide con esos filtros"><Button variant="outline" onClick={() => setParams({})}>Quitar filtros</Button></Message>
        ) : (
          <Message title="La tienda está vacía"><p>Carga 16 productos con variantes, reseñas y un historial de pedidos de julio a septiembre de 2025.</p><SeedButton /></Message>
        )
      ) : (
        <div className={`grid grid-cols-2 gap-x-4 gap-y-10 transition-opacity duration-300 md:grid-cols-3 lg:grid-cols-4 lg:gap-x-6 ${products.isPlaceholderData ? 'opacity-60' : ''}`}>
          {products.data.items.map((p, i) => <ProductCard key={p.id} p={p} index={i} />)}
        </div>
      )}

      {pages > 1 && (
        <div className="mt-14 flex items-center justify-center gap-4">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => set('page', String(page - 1))}>Anterior</Button>
          <span className="num text-xs">{page} / {pages}</span>
          <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => set('page', String(page + 1))}>Siguiente</Button>
        </div>
      )}
    </div>
  )
}

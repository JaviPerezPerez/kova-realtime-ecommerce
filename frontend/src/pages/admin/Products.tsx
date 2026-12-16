import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ChevronDown, Minus, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Button, Field, fieldClass, Message, Modal, pillFieldClass, Select, Spinner, StockBadge } from '@/components/ui'
import { useWatchProducts } from '@/features/realtime/RealtimeProvider'
import { useToast } from '@/features/toast/ToastProvider'
import { api, ApiError, errorMessage } from '@/lib/api'
import { money } from '@/lib/format'
import type { Category, Product, Variant } from '@/types/api'

const icon = 'grid size-8 shrink-0 place-items-center rounded-full transition-colors hover:bg-sunken disabled:pointer-events-none disabled:opacity-30'

function useAdminMutation<T>(fn: (input: T) => Promise<unknown>, success: string, onDone?: () => void) {
  const qc = useQueryClient()
  const toast = useToast()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      toast(success)
      onDone?.()
      for (const key of ['admin', 'products', 'product', 'cart']) void qc.invalidateQueries({ queryKey: [key] })
    },
    onError: (e) => toast(e instanceof ApiError && e.code === 'reference_conflict'
      ? 'Tiene pedidos asociados y no se puede borrar. Desactívalo en su lugar.'
      : errorMessage(e), 'error'),
  })
}

const pairsToText = (o: Record<string, string>) => Object.entries(o).map(([k, v]) => `${k}: ${v}`).join('\n')
const textToPairs = (text: string) =>
  Object.fromEntries(
    text.split('\n').flatMap((line) => {
      const i = line.indexOf(':')
      const key = line.slice(0, i).trim()
      const value = line.slice(i + 1).trim()
      return i > 0 && key && value ? [[key, value]] : []
    }),
  )

function ProductForm({ product, categories, onDone }: { product: Product | null; categories: Category[]; onDone: () => void }) {
  const [f, setF] = useState({
    category_id: product?.category_id ?? categories[0]?.id ?? '',
    slug: product?.slug ?? '', name: product?.name ?? '', brand: product?.brand ?? '',
    tagline: product?.tagline ?? '', description: product?.description ?? '',
    specs: product ? pairsToText(product.specs) : '', images: product?.images.join('\n') ?? '',
    is_active: product?.is_active ?? true,
  })
  const save = useAdminMutation(() => {
    const body = {
      ...f, tagline: f.tagline.trim() || null, specs: textToPairs(f.specs),
      images: f.images.split('\n').map((s) => s.trim()).filter(Boolean),
    }
    return product ? api.patch(`/admin/products/${product.id}`, body) : api.post('/admin/products', body)
  }, product ? 'Producto actualizado' : 'Producto creado', onDone)
  const bind = (key: 'slug' | 'name' | 'brand' | 'tagline') => ({ value: f[key], onChange: (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [key]: e.target.value }) })
  const area = (key: 'description' | 'specs' | 'images', label: string, placeholder = '') => (
    <label className="block">
      <span className="eyebrow mb-1.5 block">{label}</span>
      <textarea className={`${fieldClass} !h-24 py-2.5`} placeholder={placeholder} value={f[key]} onChange={(e) => setF({ ...f, [key]: e.target.value })} />
    </label>
  )
  return (
    <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined) }}>
      <Field label="Nombre" required {...bind('name')} />
      <Field label="Slug" required pattern="[a-z0-9]+(-[a-z0-9]+)*" placeholder="kova-k75" {...bind('slug')} />
      <div className="grid grid-cols-2 gap-4">
        <Field label="Marca" required {...bind('brand')} />
        <Select label="Categoría" value={f.category_id} onChange={(e) => setF({ ...f, category_id: e.target.value })}>
          {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </Select>
      </div>
      <Field label="Titular" maxLength={240} {...bind('tagline')} />
      {area('description', 'Descripción')}
      {area('specs', 'Especificaciones (una por línea)', 'Peso: 1,6 kg')}
      {area('images', 'Imágenes (una URL por línea)', '/images/products/kova-k75.svg')}
      <label className="flex items-center gap-3 text-sm">
        <input type="checkbox" checked={f.is_active} onChange={(e) => setF({ ...f, is_active: e.target.checked })} className="size-4 accent-[var(--signal)]" />
        Visible en la tienda
      </label>
      <Button type="submit" className="w-full" loading={save.isPending}>Guardar</Button>
    </form>
  )
}

function VariantForm({ productId, variant, onDone }: { productId: string; variant: Variant | null; onDone: () => void }) {
  const [f, setF] = useState({
    sku: variant?.sku ?? '', name: variant?.name ?? '',
    options: variant ? pairsToText(variant.options) : '',
    price: variant ? (variant.price_cents / 100).toFixed(2) : '', stock: '0',
    is_active: variant?.is_active ?? true,
  })
  const save = useAdminMutation(() => {
    const body = { sku: f.sku, name: f.name, options: textToPairs(f.options), price_cents: Math.round(Number(f.price) * 100), is_active: f.is_active }
    return variant
      ? api.patch(`/admin/variants/${variant.id}`, body)
      : api.post(`/admin/products/${productId}/variants`, { ...body, stock: Number(f.stock) })
  }, variant ? 'Variante actualizada' : 'Variante creada', onDone)
  return (
    <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined) }}>
      <Field label="Nombre" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="Grafito · Brown" />
      <Field label="SKU" required value={f.sku} onChange={(e) => setF({ ...f, sku: e.target.value })} />
      <label className="block">
        <span className="eyebrow mb-1.5 block">Opciones (una por línea)</span>
        <textarea className={`${fieldClass} !h-20 py-2.5`} placeholder={'color: Grafito\nswitch: Brown'} value={f.options} onChange={(e) => setF({ ...f, options: e.target.value })} />
      </label>
      <div className="grid grid-cols-2 gap-4">
        <Field label="Precio (€, IVA incl.)" type="number" min="0.01" step="0.01" required value={f.price} onChange={(e) => setF({ ...f, price: e.target.value })} />
        {!variant && <Field label="Stock inicial" type="number" min="0" step="1" required value={f.stock} onChange={(e) => setF({ ...f, stock: e.target.value })} />}
      </div>
      <label className="flex items-center gap-3 text-sm">
        <input type="checkbox" checked={f.is_active} onChange={(e) => setF({ ...f, is_active: e.target.checked })} className="size-4 accent-[var(--signal)]" />
        Disponible para la venta
      </label>
      <Button type="submit" className="w-full" loading={save.isPending}>Guardar</Button>
    </form>
  )
}

function StockControl({ variant }: { variant: Variant }) {
  const [delta, setDelta] = useState('')
  const adjust = useAdminMutation((d: number) => api.post(`/admin/variants/${variant.id}/stock`, { delta: d }), 'Inventario actualizado', () => setDelta(''))
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const n = Number(delta)
    if (Number.isInteger(n) && n !== 0) adjust.mutate(n)
  }
  return (
    <form onSubmit={submit} className="flex items-center gap-1">
      <button type="button" className={icon} aria-label="Restar una unidad" disabled={adjust.isPending || variant.stock === 0} onClick={() => adjust.mutate(-1)}><Minus className="size-3.5" /></button>
      <span key={variant.stock} className="num animate-tick w-10 text-center text-sm">{variant.stock}</span>
      <button type="button" className={icon} aria-label="Sumar una unidad" disabled={adjust.isPending} onClick={() => adjust.mutate(1)}><Plus className="size-3.5" /></button>
      <input className={`${pillFieldClass} num ml-1 !h-8 w-20`} placeholder="±10" aria-label={`Ajustar stock de ${variant.sku}`} value={delta} onChange={(e) => setDelta(e.target.value)} />
    </form>
  )
}

type Editing =
  | { kind: 'product'; product: Product | null }
  | { kind: 'variant'; productId: string; variant: Variant | null }
  | null

export function AdminProductsPage() {
  const [editing, setEditing] = useState<Editing>(null)
  const [expanded, setExpanded] = useState<string | null>(null)
  const products = useQuery({ queryKey: ['admin', 'products'], queryFn: () => api.get<Product[]>('/admin/products') })
  const categories = useQuery({ queryKey: ['categories'], queryFn: () => api.get<Category[]>('/categories') })
  useWatchProducts(products.data?.filter((p) => p.is_active).map((p) => p.id) ?? [])
  const removeProduct = useAdminMutation((id: string) => api.delete(`/admin/products/${id}`), 'Producto eliminado')
  const removeVariant = useAdminMutation((id: string) => api.delete(`/admin/variants/${id}`), 'Variante eliminada')
  const close = () => setEditing(null)

  if (products.isPending || categories.isPending) return <Spinner />
  if (products.isError || categories.isError) return <Message title="No se ha podido cargar el inventario"><p>{errorMessage(products.error ?? categories.error)}</p></Message>

  return (
    <>
      <div className="mb-5 flex items-center justify-between">
        <p className="text-xs text-muted"><span className="num">{products.data.length}</span> productos</p>
        <Button size="sm" onClick={() => setEditing({ kind: 'product', product: null })} disabled={!categories.data.length}><Plus className="size-3.5" aria-hidden /> Nuevo producto</Button>
      </div>
      <ul className="divide-y divide-line rounded-2xl border border-line bg-surface">
        {products.data.map((p) => {
          const open = expanded === p.id
          return (
            <li key={p.id}>
              <div className="flex items-center gap-3 p-3 sm:px-5">
                <button className="flex min-w-0 flex-1 items-center gap-3 text-left" aria-expanded={open} onClick={() => setExpanded(open ? null : p.id)}>
                  {p.images[0] ? <img src={p.images[0]} alt="" className="size-12 rounded-lg object-cover" /> : <span className="size-12 rounded-lg bg-sunken" />}
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium">{p.name}{!p.is_active && <span className="ml-2 rounded-full bg-sunken px-2 py-0.5 text-[10px] font-normal text-muted">Oculto</span>}</span>
                    <span className="block text-xs text-muted">{p.brand} · <span className="num">{p.variants.length}</span> {p.variants.length === 1 ? 'variante' : 'variantes'} · <span className="num">{p.variants.reduce((s, v) => s + v.stock, 0)}</span> uds.</span>
                  </span>
                  <ChevronDown className={`size-4 text-muted transition-transform duration-300 ${open ? 'rotate-180' : ''}`} aria-hidden />
                </button>
                <button className={icon} aria-label={`Editar ${p.name}`} onClick={() => setEditing({ kind: 'product', product: p })}><Pencil className="size-3.5" /></button>
                <button className={icon} aria-label={`Eliminar ${p.name}`} onClick={() => window.confirm(`¿Eliminar "${p.name}" y sus variantes? No se puede deshacer.`) && removeProduct.mutate(p.id)}><Trash2 className="size-3.5" /></button>
              </div>
              {open && (
                <div className="animate-rise space-y-1 border-t border-line bg-paper px-3 py-3 sm:px-5">
                  {p.variants.map((v) => (
                    <div key={v.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2">
                      <div className="min-w-40 flex-1">
                        <p className="text-sm">{v.name}{!v.is_active && <span className="ml-2 text-xs text-muted">(inactiva)</span>}</p>
                        <p className="num text-[11px] text-muted">{v.sku}</p>
                      </div>
                      <span className="w-32"><StockBadge value={v.availability} /></span>
                      <span className="num w-24 text-right text-sm">{money(v.price_cents)}</span>
                      <StockControl variant={v} />
                      <div className="flex">
                        <button className={icon} aria-label={`Editar ${v.sku}`} onClick={() => setEditing({ kind: 'variant', productId: p.id, variant: v })}><Pencil className="size-3.5" /></button>
                        <button className={icon} aria-label={`Eliminar ${v.sku}`} onClick={() => window.confirm(`¿Eliminar la variante "${v.name}"? No se puede deshacer.`) && removeVariant.mutate(v.id)}><Trash2 className="size-3.5" /></button>
                      </div>
                    </div>
                  ))}
                  <Button variant="outline" size="sm" className="mt-2" onClick={() => setEditing({ kind: 'variant', productId: p.id, variant: null })}><Plus className="size-3.5" aria-hidden /> Añadir variante</Button>
                </div>
              )}
            </li>
          )
        })}
      </ul>
      <Modal open={editing !== null} onClose={close}
        title={editing?.kind === 'variant' ? (editing.variant ? 'Editar variante' : 'Nueva variante') : editing?.product ? 'Editar producto' : 'Nuevo producto'}>
        {editing?.kind === 'product' && <ProductForm product={editing.product} categories={categories.data} onDone={close} />}
        {editing?.kind === 'variant' && <VariantForm productId={editing.productId} variant={editing.variant} onDone={close} />}
      </Modal>
    </>
  )
}

import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useAuth } from '@/features/auth/AuthProvider'
import { useWatchProducts } from '@/features/realtime/RealtimeProvider'
import { useToast } from '@/features/toast/ToastProvider'
import { api, errorMessage } from '@/lib/api'
import { availabilityFor } from '@/lib/format'
import type { Cart, CartLine, Product } from '@/types/api'

// El carrito de invitado solo guarda identificadores y cantidades: precio y stock se piden siempre a la API.
type GuestItem = { variant_id: string; product_slug: string; quantity: number }
const STORAGE_KEY = 'kova:cart'

function readGuest(): GuestItem[] {
  try {
    const raw: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]')
    if (!Array.isArray(raw)) return []
    return raw.filter(
      (i): i is GuestItem =>
        typeof i?.variant_id === 'string' && typeof i?.product_slug === 'string' &&
        Number.isInteger(i?.quantity) && i.quantity >= 1 && i.quantity <= 99,
    )
  } catch {
    return []
  }
}

interface CartApi {
  lines: CartLine[]
  subtotal: number
  count: number
  loading: boolean
  open: boolean
  setOpen: (open: boolean) => void
  add: (product: Product, variantId: string, quantity: number) => Promise<void>
  setQuantity: (variantId: string, quantity: number) => void
  remove: (variantId: string) => void
}

const CartContext = createContext<CartApi | null>(null)
export const useCart = () => {
  const ctx = useContext(CartContext)
  if (!ctx) throw new Error('useCart fuera de CartProvider')
  return ctx
}

export function CartProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const toast = useToast()
  const { session } = useAuth()
  const userId = session?.user.id
  const [open, setOpen] = useState(false)
  const [guest, setGuest] = useState(readGuest)

  useEffect(() => localStorage.setItem(STORAGE_KEY, JSON.stringify(guest)), [guest])

  const remote = useQuery({
    queryKey: ['cart', userId],
    queryFn: () => api.get<Cart>('/cart'),
    enabled: !!userId,
  })

  // Fusión al iniciar sesión. El endpoint es idempotente (se queda con la cantidad mayor).
  const merging = useRef(false)
  useEffect(() => {
    if (!userId || guest.length === 0 || merging.current) return
    merging.current = true
    api
      .post<Cart>('/cart/merge', { items: guest.map(({ variant_id, quantity }) => ({ variant_id, quantity })) })
      .then((cart) => {
        qc.setQueryData(['cart', userId], cart)
        setGuest([])
      })
      .catch((e) => toast(errorMessage(e), 'error'))
      .finally(() => { merging.current = false })
  }, [userId, guest, qc, toast])

  const slugs = useMemo(() => (userId ? [] : [...new Set(guest.map((i) => i.product_slug))]), [userId, guest])
  const guestProducts = useQueries({
    queries: slugs.map((slug) => ({
      queryKey: ['product', slug],
      queryFn: () => api.get<Product>(`/products/${slug}`),
    })),
  })

  const guestLines: CartLine[] = []
  if (!userId) {
    for (const item of guest) {
      const product = guestProducts.find((q) => q.data?.slug === item.product_slug)?.data
      const v = product?.variants.find((x) => x.id === item.variant_id)
      if (!product || !v) continue
      guestLines.push({
        variant_id: v.id, product_id: product.id, product_slug: product.slug, product_name: product.name,
        variant_name: v.name, image_url: v.image_url ?? product.images[0] ?? null,
        unit_price_cents: v.price_cents, quantity: item.quantity, line_total_cents: v.price_cents * item.quantity,
        stock: v.stock, availability: availabilityFor(v.stock),
      })
    }
  }

  const lines = userId ? (remote.data?.items ?? []) : guestLines
  useWatchProducts(lines.map((l) => l.product_id))

  // Aviso cuando el stock cae por debajo de lo que el usuario tiene en el carrito.
  const short = useRef(new Set<string>())
  useEffect(() => {
    const now = new Set(lines.filter((l) => l.quantity > l.stock).map((l) => l.variant_id))
    for (const l of lines) {
      if (now.has(l.variant_id) && !short.current.has(l.variant_id)) {
        toast(l.stock === 0 ? `${l.product_name} se acaba de agotar` : `${l.product_name}: ahora solo quedan ${l.stock}`, 'error')
      }
    }
    short.current = now
  }, [lines, toast])

  const mutation = useMutation({
    mutationFn: ({ variantId, quantity }: { variantId: string; quantity: number }) =>
      quantity > 0
        ? api.put<Cart>(`/cart/items/${variantId}`, { quantity })
        : api.delete<Cart>(`/cart/items/${variantId}`),
    scope: { id: 'cart' }, // serializa clics rápidos en +/-
    onSuccess: (cart) => {
      qc.setQueryData(['cart', userId], cart)
      void qc.invalidateQueries({ queryKey: ['quote'] })
    },
    onError: (e) => toast(errorMessage(e), 'error'),
  })

  const value: CartApi = {
    lines,
    subtotal: lines.reduce((s, l) => s + l.unit_price_cents * l.quantity, 0),
    count: lines.reduce((s, l) => s + l.quantity, 0),
    loading: userId ? remote.isLoading : guestProducts.some((q) => q.isLoading),
    open,
    setOpen,
    async add(product, variantId, quantity) {
      const current = userId
        ? (remote.data?.items.find((l) => l.variant_id === variantId)?.quantity ?? 0)
        : (guest.find((i) => i.variant_id === variantId)?.quantity ?? 0)
      const next = Math.min(current + quantity, 99)
      if (userId) {
        await mutation.mutateAsync({ variantId, quantity: next })
      } else {
        qc.setQueryData(['product', product.slug], product)
        setGuest((xs) => [...xs.filter((i) => i.variant_id !== variantId), { variant_id: variantId, product_slug: product.slug, quantity: next }])
      }
      setOpen(true)
    },
    setQuantity(variantId, quantity) {
      if (userId) mutation.mutate({ variantId, quantity })
      else setGuest((xs) => xs.map((i) => (i.variant_id === variantId ? { ...i, quantity } : i)))
    },
    remove(variantId) {
      if (userId) mutation.mutate({ variantId, quantity: 0 })
      else setGuest((xs) => xs.filter((i) => i.variant_id !== variantId))
    },
  }

  return <CartContext value={value}>{children}</CartContext>
}

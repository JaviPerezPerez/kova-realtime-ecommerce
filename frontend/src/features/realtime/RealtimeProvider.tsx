import { useQueryClient, type QueryClient } from '@tanstack/react-query'
import { createContext, useContext, useEffect, useMemo, useRef, type ReactNode } from 'react'
import { useAuth } from '@/features/auth/AuthProvider'
import { useToast } from '@/features/toast/ToastProvider'
import { env } from '@/lib/env'
import { availabilityFor, statusLabel } from '@/lib/format'
import type { Cart, OrderStatus, Product } from '@/types/api'

type ServerEvent =
  | { type: 'stock'; product_id: string; variant_id: string; stock: number; is_active: boolean }
  | { type: 'order_status'; order_id: string; order_number: string; status: OrderStatus }
  | { type: 'resync' | 'subscribed' | 'authenticated' | 'pong' | 'error' }

/** Mantiene un WebSocket con reconexión y un conjunto de productos observados con recuento de referencias. */
class LiveSocket {
  private ws: WebSocket | null = null
  private refs = new Map<string, number>()
  private token: string | null = null
  private retry = 0
  private timers: number[] = []
  private flushQueued = false
  private stopped = false
  onEvent: (e: ServerEvent) => void = () => {}

  start() {
    this.stopped = false
    this.connect()
  }

  stop() {
    this.stopped = true
    this.timers.forEach(clearTimeout)
    this.ws?.close()
    this.ws = null
  }

  setToken(token: string | null) {
    const loggedOut = this.token !== null && token === null
    this.token = token
    // El protocolo no tiene "desautenticar": al cerrar sesión se abre un socket nuevo.
    if (loggedOut) this.ws?.close()
    else if (token) this.send({ type: 'auth', token })
  }

  watch(ids: string[]) {
    ids.forEach((id) => this.refs.set(id, (this.refs.get(id) ?? 0) + 1))
    this.scheduleSubscribe()
    return () => {
      ids.forEach((id) => {
        const n = (this.refs.get(id) ?? 1) - 1
        if (n) this.refs.set(id, n)
        else this.refs.delete(id)
      })
      this.scheduleSubscribe()
    }
  }

  private scheduleSubscribe() {
    if (this.flushQueued) return
    this.flushQueued = true
    queueMicrotask(() => {
      this.flushQueued = false
      this.subscribe()
    })
  }

  private subscribe() {
    this.send({ type: 'subscribe', product_ids: [...this.refs.keys()].slice(0, 100) })
  }

  private send(message: object) {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(message))
  }

  private connect() {
    if (this.stopped) return
    const ws = new WebSocket(`${env.apiUrl.replace(/^http/, 'ws')}/api/v1/ws`)
    this.ws = ws
    let ping = 0
    ws.onopen = () => {
      this.retry = 0
      if (this.token) this.send({ type: 'auth', token: this.token })
      this.subscribe()
      ping = window.setInterval(() => this.send({ type: 'ping' }), 25_000)
      // Lo ocurrido mientras no había conexión no se ha recibido.
      this.onEvent({ type: 'resync' })
    }
    ws.onmessage = (e) => this.onEvent(JSON.parse(e.data) as ServerEvent)
    ws.onclose = () => {
      clearInterval(ping)
      if (this.stopped || this.ws !== ws) return
      const delay = Math.min(1000 * 2 ** this.retry++, 15_000) + Math.random() * 500
      this.timers.push(window.setTimeout(() => this.connect(), delay))
    }
  }
}

function applyStock(qc: QueryClient, e: Extract<ServerEvent, { type: 'stock' }>) {
  qc.setQueriesData<Product>({ queryKey: ['product'] }, (p) =>
    p?.id === e.product_id
      ? { ...p, variants: p.variants.map((v) => (v.id === e.variant_id ? { ...v, stock: e.stock, availability: availabilityFor(e.stock) } : v)) }
      : p,
  )
  qc.setQueriesData<Cart>({ queryKey: ['cart'] }, (c) =>
    c ? { ...c, items: c.items.map((l) => (l.variant_id === e.variant_id ? { ...l, stock: e.stock, availability: availabilityFor(e.stock) } : l)) } : c,
  )
  void qc.invalidateQueries({ queryKey: ['products'] })
  void qc.invalidateQueries({ queryKey: ['admin'] })
}

const RealtimeContext = createContext<LiveSocket | null>(null)

export function RealtimeProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const toast = useToast()
  const { session } = useAuth()
  const socket = useMemo(() => new LiveSocket(), [])
  const statusSeen = useRef(new Map<string, OrderStatus>())

  useEffect(() => {
    socket.onEvent = (e) => {
      switch (e.type) {
        case 'stock':
          applyStock(qc, e)
          break
        case 'order_status':
          if (statusSeen.current.get(e.order_id) !== e.status) {
            statusSeen.current.set(e.order_id, e.status)
            toast(`Pedido ${e.order_number}: ${statusLabel[e.status].toLowerCase()}`)
          }
          void qc.invalidateQueries({ queryKey: ['orders'] })
          void qc.invalidateQueries({ queryKey: ['admin'] })
          break
        case 'resync':
        case 'subscribed':
          // Cierra la ventana entre la carga por REST y el inicio de la suscripción.
          for (const key of ['product', 'products', 'cart', 'guest-product', 'orders']) {
            void qc.invalidateQueries({ queryKey: [key] })
          }
      }
    }
    socket.start()
    return () => socket.stop()
  }, [socket, qc, toast])

  const token = session?.access_token ?? null
  useEffect(() => socket.setToken(token), [socket, token])

  return <RealtimeContext value={socket}>{children}</RealtimeContext>
}

export function useWatchProducts(ids: string[]) {
  const socket = useContext(RealtimeContext)
  const key = [...new Set(ids)].sort().join(',')
  useEffect(() => {
    if (!socket || !key) return
    return socket.watch(key.split(','))
  }, [socket, key])
}

import type { Availability, OrderStatus } from '@/types/api'

const eur = new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR' })
export const money = (cents: number) => eur.format(cents / 100)

const day = new Intl.DateTimeFormat('es-ES', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Europe/Madrid' })
export const date = (iso: string) => day.format(new Date(iso))

export const availabilityFor = (stock: number): Availability =>
  stock <= 0 ? 'out_of_stock' : stock < 5 ? 'low_stock' : 'in_stock'

export const statusLabel: Record<OrderStatus, string> = {
  pending: 'Pendiente',
  confirmed: 'Confirmado',
  shipped: 'Enviado',
  delivered: 'Entregado',
  cancelled: 'Cancelado',
}

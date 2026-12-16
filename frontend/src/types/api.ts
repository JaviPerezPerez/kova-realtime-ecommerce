// Espejo de los schemas Pydantic del backend (backend/app/schemas).
export type Availability = 'in_stock' | 'low_stock' | 'out_of_stock'
export type Sort = 'relevance' | 'price_asc' | 'price_desc' | 'newest'
export type OrderStatus = 'pending' | 'confirmed' | 'shipped' | 'delivered' | 'cancelled'

export interface Category {
  id: string; slug: string; name: string; description: string | null; sort_order: number
}
export interface CatalogItem {
  id: string; category_slug: string; slug: string; name: string; brand: string
  tagline: string | null; images: string[]; rating_avg: number; rating_count: number
  created_at: string; min_price_cents: number; max_price_cents: number
  total_stock: number; availability: Availability
}
export interface Page<T> { items: T[]; total: number; page: number; page_size: number }
export type Suggestion = Pick<CatalogItem, 'slug' | 'name' | 'brand' | 'images' | 'min_price_cents'>

export interface Variant {
  id: string; sku: string; name: string; options: Record<string, string>
  price_cents: number; stock: number; image_url: string | null
  is_active: boolean; availability: Availability
}
export interface Product {
  id: string; category_id: string; slug: string; name: string; brand: string
  tagline: string | null; description: string; specs: Record<string, string>
  images: string[]; is_active: boolean; featured_rank: number
  rating_avg: number; rating_count: number; created_at: string; variants: Variant[]
}
export interface Review {
  id: string; author_name: string; rating: number; title: string | null
  body: string; created_at: string
}

export interface CartLine {
  variant_id: string; product_id: string; product_slug: string; product_name: string
  variant_name: string; image_url: string | null; unit_price_cents: number
  quantity: number; line_total_cents: number; stock: number; availability: Availability
}
export interface Cart { items: CartLine[]; subtotal_cents: number; total_quantity: number }

export interface ShippingMethod {
  code: string; name: string; price_cents: number; free_over_cents: number | null
  min_days: number; max_days: number
}
export interface Quote {
  items: {
    variant_id: string; product_name: string; variant_name: string; sku: string
    unit_price_cents: number; quantity: number; line_total_cents: number; available: number
  }[]
  currency: string; subtotal_cents: number; shipping_cents: number
  total_cents: number; tax_cents: number; tax_rate_bps: number
}
export interface Address {
  full_name: string; line1: string; line2?: string; city: string; province?: string
  postal_code: string; country: string; phone?: string
}
export interface Order {
  id: string; order_number: string; status: OrderStatus; currency: string
  subtotal_cents: number; shipping_cents: number; total_cents: number
  tax_cents: number; tax_rate_bps: number; shipping_method: string
  shipping_address: Address; created_at: string; updated_at: string
  items: {
    variant_id: string; product_name: string; variant_name: string; sku: string
    unit_price_cents: number; quantity: number; line_total_cents: number
  }[]
}
export interface Me { id: string; full_name: string | null; role: 'customer' | 'admin' }
export interface Dashboard {
  from: string; to: string; revenue_cents: number; orders_count: number
  average_order_cents: number; orders_this_month: number
  by_status: Partial<Record<OrderStatus, number>>
  by_month: { month: string; orders: number; revenue_cents: number }[]
  low_stock: { variant_id: string; sku: string; product_name: string; variant_name: string; stock: number }[]
}

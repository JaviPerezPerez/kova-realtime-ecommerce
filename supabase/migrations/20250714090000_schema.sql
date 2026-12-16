-- Kova Store · esquema base (diciembre 2026)
-- Todo el dinero se guarda en céntimos (integer). Nunca float.

create extension if not exists pg_trgm with schema extensions;

-- Esquema no expuesto por PostgREST: helpers, triggers y configuración interna.
create schema if not exists private;

create type public.user_role as enum ('customer', 'admin');
create type public.order_status as enum ('pending', 'confirmed', 'shipped', 'delivered', 'cancelled');

-- ── Usuarios ─────────────────────────────────────────────────────
create table public.profiles (
  id         uuid primary key references auth.users (id) on delete cascade,
  full_name  text check (char_length(full_name) <= 120),
  role       public.user_role not null default 'customer',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- ── Catálogo ─────────────────────────────────────────────────────
create table public.categories (
  id          uuid primary key default gen_random_uuid(),
  slug        text not null unique check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  name        text not null check (char_length(name) between 1 and 80),
  description text,
  sort_order  integer not null default 0,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

create table public.products (
  id           uuid primary key default gen_random_uuid(),
  category_id  uuid not null references public.categories (id) on delete restrict,
  slug         text not null unique check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  name         text not null check (char_length(name) between 1 and 160),
  brand        text not null,
  tagline      text,
  description  text not null default '',
  specs        jsonb not null default '{}' check (jsonb_typeof(specs) = 'object'),
  images       text[] not null default '{}',
  is_active    boolean not null default true,
  -- Valor para la ordenación por "relevancia".
  featured_rank integer not null default 0,
  -- Desnormalizados; los mantiene el trigger de reviews.
  rating_avg   numeric(3, 2) not null default 0 check (rating_avg between 0 and 5),
  rating_count integer not null default 0 check (rating_count >= 0),
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

create table public.product_variants (
  id          uuid primary key default gen_random_uuid(),
  product_id  uuid not null references public.products (id) on delete cascade,
  sku         text not null unique,
  name        text not null,
  -- {"color": "Grafito", "switch": "Brown", "size": "75%"}
  options     jsonb not null default '{}' check (jsonb_typeof(options) = 'object'),
  price_cents integer not null check (price_cents > 0),
  -- Última línea de defensa contra la sobreventa, por debajo de cualquier lógica.
  stock       integer not null default 0 check (stock >= 0),
  image_url   text,
  is_active   boolean not null default true,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

-- ── Carrito ──────────────────────────────────────────────────────
create table public.cart_items (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  variant_id uuid not null references public.product_variants (id) on delete cascade,
  quantity   integer not null check (quantity between 1 and 99),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, variant_id)
);

-- ── Envío y configuración ────────────────────────────────────────
create table public.shipping_methods (
  code                 text primary key,
  name                 text not null,
  price_cents          integer not null check (price_cents >= 0),
  free_over_cents      integer check (free_over_cents > 0),
  min_days             integer not null check (min_days >= 0),
  max_days             integer not null,
  is_active            boolean not null default true,
  check (max_days >= min_days)
);

insert into public.shipping_methods (code, name, price_cents, free_over_cents, min_days, max_days) values
  ('standard', 'Envío estándar', 495, 10000, 3, 5),
  ('express',  'Envío exprés',   995, null,  1, 2),
  ('pickup',   'Recogida en tienda', 0, null, 0, 1);

create table private.store_settings (
  singleton    boolean primary key default true check (singleton),
  currency     char(3) not null default 'EUR',
  -- IVA en puntos básicos. Los precios de catálogo lo incluyen (B2C en España).
  tax_rate_bps integer not null default 2100 check (tax_rate_bps between 0 and 10000)
);

insert into private.store_settings default values;

-- ── Pedidos ──────────────────────────────────────────────────────
create sequence private.order_number_seq start 10001;

create table public.orders (
  id               uuid primary key default gen_random_uuid(),
  order_number     text not null unique,
  user_id          uuid not null references public.profiles (id) on delete restrict,
  status           public.order_status not null default 'pending',
  currency         char(3) not null,
  subtotal_cents   integer not null check (subtotal_cents >= 0),
  shipping_cents   integer not null check (shipping_cents >= 0),
  total_cents      integer not null check (total_cents >= 0),
  -- IVA incluido en total_cents (desglose para la factura).
  tax_cents        integer not null check (tax_cents >= 0),
  tax_rate_bps     integer not null,
  shipping_method  text not null references public.shipping_methods (code),
  shipping_address jsonb not null check (jsonb_typeof(shipping_address) = 'object'),
  payment_ref      text not null unique,
  idempotency_key  uuid not null,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  unique (user_id, idempotency_key),
  check (total_cents = subtotal_cents + shipping_cents)
);

create table public.order_items (
  id               uuid primary key default gen_random_uuid(),
  order_id         uuid not null references public.orders (id) on delete cascade,
  variant_id       uuid not null references public.product_variants (id) on delete restrict,
  -- Snapshot: una factura no cambia porque después se edite el catálogo.
  product_name     text not null,
  variant_name     text not null,
  sku              text not null,
  unit_price_cents integer not null check (unit_price_cents > 0),
  quantity         integer not null check (quantity > 0),
  line_total_cents integer generated always as (unit_price_cents * quantity) stored,
  unique (order_id, variant_id)
);

-- ── Reseñas ──────────────────────────────────────────────────────
create table public.reviews (
  id          uuid primary key default gen_random_uuid(),
  product_id  uuid not null references public.products (id) on delete cascade,
  user_id     uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  author_name text not null default '',
  rating      smallint not null check (rating between 1 and 5),
  title       text check (char_length(title) <= 120),
  body        text not null check (char_length(body) between 1 and 4000),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  unique (product_id, user_id)
);

-- ── Índices ──────────────────────────────────────────────────────
-- (Los unique ya cubren slug, sku, cart_items.user_id, order_items.order_id,
--  orders.user_id y reviews.product_id como columna líder.)
create index products_category_idx   on public.products (category_id);
create index products_relevance_idx  on public.products (featured_rank desc, id) where is_active;
create index products_newest_idx     on public.products (created_at desc, id) where is_active;
create index products_rating_idx     on public.products (rating_avg) where is_active;
create index products_name_trgm_idx  on public.products using gin (name extensions.gin_trgm_ops);
create index products_brand_trgm_idx on public.products using gin (brand extensions.gin_trgm_ops);

create index variants_product_idx    on public.product_variants (product_id);
create index variants_price_idx      on public.product_variants (price_cents) where is_active;
create index variants_low_stock_idx  on public.product_variants (stock) where is_active and stock < 5;

create index cart_items_variant_idx  on public.cart_items (variant_id);

create index orders_user_created_idx on public.orders (user_id, created_at desc);
create index orders_created_idx      on public.orders (created_at desc);
create index orders_status_idx       on public.orders (status, created_at desc);
create index orders_shipping_idx     on public.orders (shipping_method);
create index order_items_variant_idx on public.order_items (variant_id);

create index reviews_product_created_idx on public.reviews (product_id, created_at desc);
create index reviews_user_idx            on public.reviews (user_id);

-- ── Vista de catálogo para filtros combinados ────────────────────
-- security_invoker: la vista respeta la RLS de quien consulta.
create view public.catalog_products
with (security_invoker = true) as
select
  p.id, p.category_id, c.slug as category_slug, p.slug, p.name, p.brand, p.tagline,
  p.images, p.featured_rank, p.rating_avg, p.rating_count, p.created_at,
  min(v.price_cents) as min_price_cents,
  max(v.price_cents) as max_price_cents,
  sum(v.stock)::integer as total_stock
from public.products p
join public.categories c on c.id = p.category_id
join public.product_variants v on v.product_id = p.id and v.is_active
where p.is_active
group by p.id, c.slug;

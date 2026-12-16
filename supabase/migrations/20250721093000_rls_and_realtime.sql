-- Kova Store · privilegios, Row Level Security y Realtime (diciembre 2026)
--
-- Dos capas: GRANT decide qué operaciones y columnas existen para cada rol;
-- RLS decide sobre qué filas. Se parte de cero y se concede lo mínimo.

alter table public.profiles         enable row level security;
alter table public.categories       enable row level security;
alter table public.products         enable row level security;
alter table public.product_variants enable row level security;
alter table public.cart_items       enable row level security;
alter table public.shipping_methods enable row level security;
alter table public.orders           enable row level security;
alter table public.order_items      enable row level security;
alter table public.reviews          enable row level security;
alter table private.store_settings  enable row level security;

revoke all on
  public.profiles, public.categories, public.products, public.product_variants,
  public.cart_items, public.shipping_methods, public.orders, public.order_items,
  public.reviews, public.catalog_products
from anon, authenticated;

-- ── Grants ───────────────────────────────────────────────────────
grant select on
  public.categories, public.products, public.product_variants,
  public.shipping_methods, public.reviews, public.catalog_products
to anon, authenticated;

grant select on public.profiles, public.orders, public.order_items to authenticated;

-- El usuario solo puede editar su nombre. `role` queda fuera: sin escalada.
grant update (full_name) on public.profiles to authenticated;

grant select, delete on public.cart_items to authenticated;
grant insert (user_id, variant_id, quantity) on public.cart_items to authenticated;
grant update (quantity) on public.cart_items to authenticated;

grant insert (product_id, user_id, rating, title, body) on public.reviews to authenticated;
grant update (rating, title, body) on public.reviews to authenticated;
grant delete on public.reviews to authenticated;

-- Escritura de catálogo: el GRANT la abre a authenticated y la RLS la limita a admin.
grant insert, update, delete on public.categories to authenticated;
grant insert (category_id, slug, name, brand, tagline, description, specs, images, is_active, featured_rank),
      update (category_id, slug, name, brand, tagline, description, specs, images, is_active, featured_rank),
      delete
on public.products to authenticated;
-- `stock` no es actualizable directamente: solo cambia vía place_order,
-- adjust_stock o transition_order, que toman el lock de fila.
grant insert (product_id, sku, name, options, price_cents, stock, image_url, is_active),
      update (sku, name, options, price_cents, image_url, is_active),
      delete
on public.product_variants to authenticated;

-- Backend (service_role salta RLS, pero necesita privilegios).
grant usage on schema private to authenticated, service_role;
grant select on private.store_settings to service_role;
grant usage on sequence private.order_number_seq to service_role;
grant all on
  public.profiles, public.categories, public.products, public.product_variants,
  public.cart_items, public.shipping_methods, public.orders, public.order_items,
  public.reviews
to service_role;
grant select on public.catalog_products to service_role;

-- ── Ejecución de funciones ───────────────────────────────────────
revoke execute on all functions in schema private from public, anon, authenticated;
grant execute on function private.is_admin() to authenticated;

revoke execute on function
  public.place_order(uuid, uuid, text, jsonb, text, integer),
  public.adjust_stock(uuid, uuid, integer),
  public.transition_order(uuid, uuid, public.order_status),
  public.merge_guest_cart(jsonb)
from public, anon, authenticated;

grant execute on function
  public.place_order(uuid, uuid, text, jsonb, text, integer),
  public.adjust_stock(uuid, uuid, integer),
  public.transition_order(uuid, uuid, public.order_status)
to service_role;

grant execute on function public.merge_guest_cart(jsonb) to authenticated;

-- ── Políticas ────────────────────────────────────────────────────
-- auth.uid() e is_admin() van envueltos en (select ...) para que Postgres los
-- evalúe una vez por sentencia (initPlan) y no una vez por fila.

-- profiles
create policy "profiles: read own or admin" on public.profiles
  for select to authenticated
  using (id = (select auth.uid()) or (select private.is_admin()));
create policy "profiles: update own" on public.profiles
  for update to authenticated
  using (id = (select auth.uid()))
  with check (id = (select auth.uid()));

-- categories
create policy "categories: public read" on public.categories
  for select to anon, authenticated using (true);
create policy "categories: admin insert" on public.categories
  for insert to authenticated with check ((select private.is_admin()));
create policy "categories: admin update" on public.categories
  for update to authenticated
  using ((select private.is_admin())) with check ((select private.is_admin()));
create policy "categories: admin delete" on public.categories
  for delete to authenticated using ((select private.is_admin()));

-- products
create policy "products: anon read active" on public.products
  for select to anon using (is_active);
create policy "products: read active or admin" on public.products
  for select to authenticated using (is_active or (select private.is_admin()));
create policy "products: admin insert" on public.products
  for insert to authenticated with check ((select private.is_admin()));
create policy "products: admin update" on public.products
  for update to authenticated
  using ((select private.is_admin())) with check ((select private.is_admin()));
create policy "products: admin delete" on public.products
  for delete to authenticated using ((select private.is_admin()));

-- product_variants
create policy "variants: anon read active" on public.product_variants
  for select to anon
  using (is_active and exists (
    select 1 from public.products p where p.id = product_id and p.is_active));
create policy "variants: read active or admin" on public.product_variants
  for select to authenticated
  using ((select private.is_admin()) or (is_active and exists (
    select 1 from public.products p where p.id = product_id and p.is_active)));
create policy "variants: admin insert" on public.product_variants
  for insert to authenticated with check ((select private.is_admin()));
create policy "variants: admin update" on public.product_variants
  for update to authenticated
  using ((select private.is_admin())) with check ((select private.is_admin()));
create policy "variants: admin delete" on public.product_variants
  for delete to authenticated using ((select private.is_admin()));

-- shipping_methods
create policy "shipping: public read active" on public.shipping_methods
  for select to anon, authenticated using (is_active);

-- cart_items: estrictamente del dueño, también para admins.
create policy "cart: read own" on public.cart_items
  for select to authenticated using (user_id = (select auth.uid()));
create policy "cart: insert own" on public.cart_items
  for insert to authenticated with check (user_id = (select auth.uid()));
create policy "cart: update own" on public.cart_items
  for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "cart: delete own" on public.cart_items
  for delete to authenticated using (user_id = (select auth.uid()));

-- orders / order_items: solo lectura. Se escriben exclusivamente vía RPC.
create policy "orders: read own or admin" on public.orders
  for select to authenticated
  using (user_id = (select auth.uid()) or (select private.is_admin()));
create policy "order_items: read own or admin" on public.order_items
  for select to authenticated
  using ((select private.is_admin()) or exists (
    select 1 from public.orders o
    where o.id = order_id and o.user_id = (select auth.uid())));

-- reviews: solo puede opinar quien ha recibido el producto.
create policy "reviews: public read" on public.reviews
  for select to anon, authenticated using (true);
create policy "reviews: verified buyers insert" on public.reviews
  for insert to authenticated
  with check (
    user_id = (select auth.uid())
    and exists (
      select 1
      from public.orders o
      join public.order_items oi on oi.order_id = o.id
      join public.product_variants v on v.id = oi.variant_id
      where o.user_id = (select auth.uid())
        and o.status = 'delivered'
        and v.product_id = reviews.product_id));
create policy "reviews: update own" on public.reviews
  for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "reviews: delete own or admin" on public.reviews
  for delete to authenticated
  using (user_id = (select auth.uid()) or (select private.is_admin()));

-- ── Realtime ─────────────────────────────────────────────────────
-- product_variants: contador de stock en vivo (también invitados).
-- orders: cambios de estado; la RLS hace que cada cliente reciba solo los suyos.
alter publication supabase_realtime add table public.product_variants, public.orders;

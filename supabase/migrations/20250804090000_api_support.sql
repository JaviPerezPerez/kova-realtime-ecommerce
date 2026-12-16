-- Kova Store · soporte para la API (diciembre 2026)

-- ── Privacidad de reseñas ────────────────────────────────────────
-- La lectura pública no debe exponer el UUID interno de cada comprador.
revoke select on public.reviews from anon, authenticated;
grant select (id, product_id, author_name, rating, title, body, created_at, updated_at)
  on public.reviews to anon, authenticated;

-- ── Búsqueda ─────────────────────────────────────────────────────
-- Devuelve filas de la vista, así PostgREST puede encadenar filtros, orden y
-- paginación. El término llega como parámetro: no se interpola en ningún filtro.
create function public.search_catalog(p_query text)
returns setof public.catalog_products
language sql
stable
security invoker
set search_path = ''
as $$
  select c.*
  from public.catalog_products c,
       (select '%' || replace(replace(replace(left(p_query, 100),
          '\', '\\'), '%', '\%'), '_', '\_') || '%' as pattern) q
  where c.name ilike q.pattern
     or c.brand ilike q.pattern
     or c.tagline ilike q.pattern;
$$;

revoke execute on function public.search_catalog(text) from public;
grant execute on function public.search_catalog(text) to anon, authenticated, service_role;

-- ── Presupuesto del carrito ──────────────────────────────────────
-- Lo que se muestra en el resumen del checkout. Solo lectura, sin locks:
-- la comprobación vinculante la sigue haciendo place_order.
create function public.quote_cart(p_user_id uuid, p_shipping_method text)
returns jsonb
language plpgsql
stable
security invoker
set search_path = ''
as $$
declare
  v_settings private.store_settings;
  v_method   public.shipping_methods;
  v_items    jsonb;
  v_subtotal integer;
  v_shipping integer;
begin
  select jsonb_agg(jsonb_build_object(
           'variant_id',       v.id,
           'product_name',     p.name,
           'variant_name',     v.name,
           'sku',              v.sku,
           'unit_price_cents', v.price_cents,
           'quantity',         c.quantity,
           'line_total_cents', v.price_cents * c.quantity,
           'available',        case when v.is_active and p.is_active then v.stock else 0 end
         ) order by c.created_at, c.id),
         sum(v.price_cents * c.quantity)::integer
  into v_items, v_subtotal
  from public.cart_items c
  join public.product_variants v on v.id = c.variant_id
  join public.products p on p.id = v.product_id
  where c.user_id = p_user_id;

  if v_items is null then
    raise exception 'Cart is empty' using errcode = 'KV003';
  end if;

  select * into v_method from public.shipping_methods
  where code = p_shipping_method and is_active;
  if not found then
    raise exception 'Invalid shipping method' using errcode = 'KV004';
  end if;

  select * into strict v_settings from private.store_settings;

  v_shipping := case
    when v_method.free_over_cents is not null and v_subtotal >= v_method.free_over_cents then 0
    else v_method.price_cents
  end;

  return jsonb_build_object(
    'items',          v_items,
    'currency',       v_settings.currency,
    'subtotal_cents', v_subtotal,
    'shipping_cents', v_shipping,
    'total_cents',    v_subtotal + v_shipping,
    'tax_cents',      round((v_subtotal + v_shipping)::numeric * v_settings.tax_rate_bps
                            / (10000 + v_settings.tax_rate_bps))::integer,
    'tax_rate_bps',   v_settings.tax_rate_bps
  );
end;
$$;

-- ── KPIs del backoffice ──────────────────────────────────────────
-- Agregados en la base de datos: la API no se trae los pedidos para sumarlos.
-- Los días se cortan en hora de Madrid. Los pedidos cancelados no computan.
create function public.admin_dashboard(p_actor_id uuid, p_from date, p_to date)
returns jsonb
language plpgsql
stable
security invoker
set search_path = ''
as $$
declare
  v_start  timestamptz := p_from::timestamp at time zone 'Europe/Madrid';
  v_end    timestamptz := (p_to + 1)::timestamp at time zone 'Europe/Madrid';
  v_result jsonb;
begin
  if not exists (select 1 from public.profiles where id = p_actor_id and role = 'admin') then
    raise exception 'Admin role required' using errcode = 'KV007';
  end if;

  with scoped as (
    select total_cents, status, created_at at time zone 'Europe/Madrid' as local_at
    from public.orders
    where created_at >= v_start and created_at < v_end
  ),
  valid as (select * from scoped where status <> 'cancelled')
  select jsonb_build_object(
    'from', p_from,
    'to', p_to,
    'revenue_cents',       coalesce((select sum(total_cents) from valid), 0),
    'orders_count',        (select count(*) from valid),
    'average_order_cents', coalesce((select round(avg(total_cents)) from valid), 0),
    'orders_this_month',   (select count(*) from valid
                            where date_trunc('month', local_at) = date_trunc('month', p_to::timestamp)),
    'by_status', coalesce((
      select jsonb_object_agg(status, n)
      from (select status, count(*) as n from scoped group by status) s), '{}'::jsonb),
    'by_month', coalesce((
      select jsonb_agg(jsonb_build_object('month', month, 'orders', n, 'revenue_cents', revenue) order by month)
      from (select to_char(local_at, 'YYYY-MM') as month, count(*) as n, sum(total_cents) as revenue
            from valid group by 1) m), '[]'::jsonb),
    'low_stock', coalesce((
      select jsonb_agg(jsonb_build_object(
               'variant_id', v.id, 'sku', v.sku, 'product_name', p.name,
               'variant_name', v.name, 'stock', v.stock) order by v.stock, v.sku)
      from public.product_variants v
      join public.products p on p.id = v.product_id
      where v.is_active and p.is_active and v.stock < 5), '[]'::jsonb)
  ) into v_result;

  return v_result;
end;
$$;

revoke execute on function
  public.quote_cart(uuid, text),
  public.admin_dashboard(uuid, date, date)
from public, anon, authenticated;

grant execute on function
  public.quote_cart(uuid, text),
  public.admin_dashboard(uuid, date, date)
to service_role;

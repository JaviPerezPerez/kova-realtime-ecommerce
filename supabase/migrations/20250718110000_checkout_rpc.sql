-- Kova Store · funciones transaccionales (diciembre 2026)
--
-- Son SECURITY INVOKER y solo ejecutables por service_role (ver grants al final):
-- las llama FastAPI después de verificar el JWT y el pago. Si `authenticated`
-- pudiera ejecutarlas, se crearían pedidos vía PostgREST sin pasar por el pago.
--
-- Errores de dominio (SQLSTATE), para que la API los traduzca a HTTP:
--   KV001  stock insuficiente        -> 409
--   KV002  el total ha cambiado      -> 409
--   KV003  carrito vacío             -> 422
--   KV004  método de envío inválido  -> 422
--   KV005  recurso no encontrado     -> 404
--   KV006  transición no permitida   -> 409
--   KV007  requiere rol admin        -> 403

create function public.place_order(
  p_user_id              uuid,
  p_idempotency_key      uuid,
  p_shipping_method      text,
  p_shipping_address     jsonb,
  p_payment_ref          text,
  -- El total que el usuario vio y aceptó. No se usa para cobrar, solo para
  -- abortar si el precio calculado aquí es distinto.
  p_expected_total_cents integer
)
returns public.orders
language plpgsql
security invoker
set search_path = ''
as $$
declare
  v_order       public.orders;
  v_settings    private.store_settings;
  v_method      public.shipping_methods;
  v_cart_ids    uuid[];
  v_variant_ids uuid[];
  v_quantities  integer[];
  v_shortages   jsonb;
  v_subtotal    integer;
  v_shipping    integer;
  v_total       integer;
begin
  -- 1. Serializa los checkouts de un mismo usuario (doble clic, dos pestañas).
  perform pg_advisory_xact_lock(hashtextextended('kova:checkout:' || p_user_id::text, 0));

  -- 2. Idempotencia: un reintento de red devuelve el pedido ya creado.
  select * into v_order from public.orders
  where user_id = p_user_id and idempotency_key = p_idempotency_key;
  if found then
    return v_order;
  end if;

  -- 3. Congela el carrito. Los artículos salen de la BD, nunca del request.
  select array_agg(id), array_agg(variant_id), array_agg(quantity)
  into v_cart_ids, v_variant_ids, v_quantities
  from (
    select id, variant_id, quantity from public.cart_items
    where user_id = p_user_id
    order by variant_id
    for update
  ) c;

  if v_cart_ids is null then
    raise exception 'Cart is empty' using errcode = 'KV003';
  end if;

  -- 4. Bloqueo pesimista de las variantes, siempre en orden de id para que dos
  --    carritos con los mismos productos no puedan hacer deadlock.
  perform 1 from public.product_variants
  where id = any (v_variant_ids)
  order by id
  for update;

  -- 5. Con los locks tomados, esta sentencia ve el stock ya confirmado por
  --    cualquier transacción que nos precediera.
  select jsonb_agg(jsonb_build_object(
           'variant_id', v.id,
           'requested',  c.quantity,
           'available',  case when v.is_active and p.is_active then v.stock else 0 end))
  into v_shortages
  from unnest(v_variant_ids, v_quantities) as c (variant_id, quantity)
  join public.product_variants v on v.id = c.variant_id
  join public.products p on p.id = v.product_id
  where not v.is_active or not p.is_active or v.stock < c.quantity;

  if v_shortages is not null then
    raise exception 'Insufficient stock'
      using errcode = 'KV001', detail = v_shortages::text;
  end if;

  -- 6. Precios, envío e IVA calculados íntegramente aquí.
  select sum(v.price_cents * c.quantity)::integer into v_subtotal
  from unnest(v_variant_ids, v_quantities) as c (variant_id, quantity)
  join public.product_variants v on v.id = c.variant_id;

  select * into v_method from public.shipping_methods
  where code = p_shipping_method and is_active;
  if not found then
    raise exception 'Invalid shipping method' using errcode = 'KV004';
  end if;

  v_shipping := case
    when v_method.free_over_cents is not null and v_subtotal >= v_method.free_over_cents then 0
    else v_method.price_cents
  end;
  v_total := v_subtotal + v_shipping;

  if p_expected_total_cents is distinct from v_total then
    raise exception 'Order total changed'
      using errcode = 'KV002',
            detail = jsonb_build_object('expected', p_expected_total_cents, 'actual', v_total)::text;
  end if;

  select * into strict v_settings from private.store_settings;

  -- 7. Pedido, líneas, descuento de stock y vaciado del carrito: todo o nada.
  insert into public.orders (
    order_number, user_id, currency, subtotal_cents, shipping_cents, total_cents,
    tax_cents, tax_rate_bps, shipping_method, shipping_address, payment_ref, idempotency_key
  ) values (
    'KV-' || nextval('private.order_number_seq'),
    p_user_id, v_settings.currency, v_subtotal, v_shipping, v_total,
    round(v_total::numeric * v_settings.tax_rate_bps / (10000 + v_settings.tax_rate_bps)),
    v_settings.tax_rate_bps, p_shipping_method, p_shipping_address, p_payment_ref, p_idempotency_key
  )
  returning * into v_order;

  insert into public.order_items
    (order_id, variant_id, product_name, variant_name, sku, unit_price_cents, quantity)
  select v_order.id, v.id, p.name, v.name, v.sku, v.price_cents, c.quantity
  from unnest(v_variant_ids, v_quantities) as c (variant_id, quantity)
  join public.product_variants v on v.id = c.variant_id
  join public.products p on p.id = v.product_id;

  update public.product_variants v
  set stock = v.stock - c.quantity
  from unnest(v_variant_ids, v_quantities) as c (variant_id, quantity)
  where v.id = c.variant_id;

  delete from public.cart_items where id = any (v_cart_ids);

  return v_order;
end;
$$;

-- ── Ajuste de inventario (admin) ─────────────────────────────────
-- Delta relativo y no valor absoluto: "+10" no pisa una venta simultánea.
create function public.adjust_stock(
  p_actor_id   uuid,
  p_variant_id uuid,
  p_delta      integer
)
returns public.product_variants
language plpgsql
security invoker
set search_path = ''
as $$
declare
  v_variant public.product_variants;
begin
  perform 1 from public.profiles where id = p_actor_id and role = 'admin' for share;
  if not found then
    raise exception 'Admin role required' using errcode = 'KV007';
  end if;

  select * into v_variant from public.product_variants
  where id = p_variant_id for update;
  if not found then
    raise exception 'Variant not found' using errcode = 'KV005';
  end if;

  if v_variant.stock + p_delta < 0 then
    raise exception 'Insufficient stock'
      using errcode = 'KV001',
            detail = jsonb_build_object('available', v_variant.stock, 'delta', p_delta)::text;
  end if;

  update public.product_variants set stock = stock + p_delta
  where id = p_variant_id
  returning * into v_variant;

  return v_variant;
end;
$$;

-- ── Máquina de estados del pedido (admin) ────────────────────────
--   pending -> confirmed -> shipped -> delivered
--   pending | confirmed -> cancelled  (repone stock)
create function public.transition_order(
  p_actor_id   uuid,
  p_order_id   uuid,
  p_new_status public.order_status
)
returns public.orders
language plpgsql
security invoker
set search_path = ''
as $$
declare
  v_order public.orders;
begin
  perform 1 from public.profiles where id = p_actor_id and role = 'admin' for share;
  if not found then
    raise exception 'Admin role required' using errcode = 'KV007';
  end if;

  -- El lock del pedido impide que dos cancelaciones simultáneas repongan dos veces.
  select * into v_order from public.orders where id = p_order_id for update;
  if not found then
    raise exception 'Order not found' using errcode = 'KV005';
  end if;

  if not (case v_order.status
    when 'pending'   then p_new_status in ('confirmed', 'cancelled')
    when 'confirmed' then p_new_status in ('shipped', 'cancelled')
    when 'shipped'   then p_new_status = 'delivered'
    else false
  end) then
    raise exception 'Invalid transition: % -> %', v_order.status, p_new_status
      using errcode = 'KV006';
  end if;

  if p_new_status = 'cancelled' then
    perform 1 from public.product_variants
    where id in (select variant_id from public.order_items where order_id = p_order_id)
    order by id
    for update;

    update public.product_variants v
    set stock = v.stock + i.quantity
    from public.order_items i
    where i.order_id = p_order_id and i.variant_id = v.id;
  end if;

  update public.orders set status = p_new_status
  where id = p_order_id
  returning * into v_order;

  return v_order;
end;
$$;

-- ── Fusión del carrito de invitado al iniciar sesión ─────────────
-- Esta sí la llama el usuario: corre como invoker, así que aplica su RLS.
-- Se queda con la cantidad mayor (no suma), por lo que reintentarla es inocuo.
create function public.merge_guest_cart(p_items jsonb)
returns setof public.cart_items
language plpgsql
security invoker
set search_path = ''
as $$
begin
  if (select auth.uid()) is null then
    raise exception 'Authentication required' using errcode = '42501';
  end if;
  if jsonb_typeof(p_items) is distinct from 'array' or jsonb_array_length(p_items) > 100 then
    raise exception 'p_items must be an array of at most 100 items' using errcode = '22023';
  end if;

  insert into public.cart_items as ci (user_id, variant_id, quantity)
  select (select auth.uid()), i.variant_id, least(max(i.quantity), 99)
  from jsonb_to_recordset(p_items) as i (variant_id uuid, quantity integer)
  join public.product_variants v on v.id = i.variant_id and v.is_active
  where i.quantity > 0
  group by i.variant_id
  order by i.variant_id
  on conflict (user_id, variant_id)
  do update set quantity = greatest(ci.quantity, excluded.quantity);

  return query
  select * from public.cart_items where user_id = (select auth.uid());
end;
$$;

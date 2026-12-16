-- Kova Store · auditoría de seguridad (septiembre 2025)
--
-- La política original solo comprobaba el dueño de la fila. Las claves foráneas
-- no pasan por RLS, así que por PostgREST se podía meter en el carrito propio una
-- variante desactivada (y usar el resultado para sondear si un UUID existe).

drop policy "cart: insert own" on public.cart_items;

create policy "cart: insert own" on public.cart_items
  for insert to authenticated
  with check (
    user_id = (select auth.uid())
    and exists (
      select 1
      from public.product_variants v
      join public.products p on p.id = v.product_id
      where v.id = cart_items.variant_id and v.is_active and p.is_active));

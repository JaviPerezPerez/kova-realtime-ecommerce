-- Kova Store · helpers y triggers (diciembre 2026)

-- SECURITY DEFINER para leer profiles sin recursión de RLS.
-- El rol se lee de la tabla y no del JWT: revocar un admin surte efecto al instante.
create function private.is_admin()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1 from public.profiles
    where id = (select auth.uid()) and role = 'admin'
  );
$$;

create function private.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

create trigger set_updated_at before update on public.profiles
  for each row execute function private.set_updated_at();
create trigger set_updated_at before update on public.categories
  for each row execute function private.set_updated_at();
create trigger set_updated_at before update on public.products
  for each row execute function private.set_updated_at();
create trigger set_updated_at before update on public.product_variants
  for each row execute function private.set_updated_at();
create trigger set_updated_at before update on public.cart_items
  for each row execute function private.set_updated_at();
create trigger set_updated_at before update on public.orders
  for each row execute function private.set_updated_at();
create trigger set_updated_at before update on public.reviews
  for each row execute function private.set_updated_at();

-- ── Alta de usuario ──────────────────────────────────────────────
-- raw_user_meta_data lo controla el cliente: de ahí solo se toma el nombre.
-- El rol NUNCA se deriva de los metadatos; siempre nace como 'customer'.
create function private.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, full_name)
  values (new.id, left(nullif(trim(new.raw_user_meta_data ->> 'full_name'), ''), 120));
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function private.handle_new_user();

-- ── Autor de reseña ──────────────────────────────────────────────
-- El nombre visible lo fija la base de datos, no el payload.
create function private.set_review_author()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  select coalesce(full_name, 'Cliente de Kova') into new.author_name
  from public.profiles where id = new.user_id;
  return new;
end;
$$;

create trigger set_review_author
  before insert on public.reviews
  for each row execute function private.set_review_author();

-- ── Valoración agregada ──────────────────────────────────────────
create function private.refresh_product_rating()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_product_id uuid := coalesce(new.product_id, old.product_id);
begin
  -- Serializa por producto. Sin este lock, dos reseñas simultáneas calcularían
  -- la media sobre snapshots que no se ven entre sí.
  perform 1 from public.products where id = v_product_id for no key update;

  update public.products p
  set rating_avg = s.avg_rating, rating_count = s.n
  from (
    select coalesce(round(avg(rating), 2), 0) as avg_rating, count(*)::integer as n
    from public.reviews where product_id = v_product_id
  ) s
  where p.id = v_product_id;

  return null;
end;
$$;

create trigger refresh_product_rating
  after insert or delete or update of rating on public.reviews
  for each row execute function private.refresh_product_rating();

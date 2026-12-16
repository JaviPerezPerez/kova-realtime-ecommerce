-- Kova Store · búsqueda por inicio de palabra (diciembre 2026)
-- Con coincidencia por subcadena, "lum" devolvía el K75 ("aluminio") antes que Lumen.

create or replace function public.search_catalog(p_query text)
returns setof public.catalog_products
language sql
stable
security invoker
set search_path = ''
as $$
  select c.*
  from public.catalog_products c,
       (select replace(replace(replace(left(trim(p_query), 100),
          '\', '\\'), '%', '\%'), '_', '\_') as term) q
  where q.term <> ''
    and (' ' || c.name || ' ' || c.brand || ' ' || coalesce(c.tagline, ''))
        ilike '% ' || q.term || '%';
$$;

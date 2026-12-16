from typing import Any
from uuid import UUID

from postgrest import AsyncPostgrestClient
from postgrest.exceptions import APIError

from app.core.errors import NotFound
from app.schemas.catalog import CatalogFilters, Sort

PRODUCT_COLUMNS = (
    "id,category_id,slug,name,brand,tagline,description,specs,images,is_active,"
    "featured_rank,rating_avg,rating_count,created_at"
)
VARIANT_COLUMNS = "id,sku,name,options,price_cents,stock,image_url,is_active"
REVIEW_COLUMNS = "id,author_name,rating,title,body,created_at"

_ORDERING: dict[Sort, tuple[str, bool]] = {
    Sort.RELEVANCE: ("featured_rank", True),
    Sort.PRICE_ASC: ("min_price_cents", False),
    Sort.PRICE_DESC: ("min_price_cents", True),
    Sort.NEWEST: ("created_at", True),
}


class CatalogRepository:
    def __init__(self, client: AsyncPostgrestClient) -> None:
        self._db = client

    def _filtered(self, f: CatalogFilters, **select_kwargs: Any):
        if f.q:
            query = self._db.rpc("search_catalog", {"p_query": f.q}, **select_kwargs).select("*")
        else:
            query = self._db.from_("catalog_products").select("*", **select_kwargs)
        if f.category:
            query = query.eq("category_slug", f.category)
        # Solapamiento de rangos: alguna variante puede caer dentro del filtro.
        if f.min_price_cents is not None:
            query = query.gte("max_price_cents", f.min_price_cents)
        if f.max_price_cents is not None:
            query = query.lte("min_price_cents", f.max_price_cents)
        if f.in_stock:
            query = query.gt("total_stock", 0)
        if f.min_rating is not None:
            query = query.gte("rating_avg", f.min_rating)
        return query

    async def list_products(self, f: CatalogFilters) -> tuple[list[dict], int]:
        column, desc = _ORDERING[f.sort]
        start = (f.page - 1) * f.page_size
        query = (
            self._filtered(f, count="exact")
            .order(column, desc=desc)
            .order("id")  # desempate estable entre páginas
            .range(start, start + f.page_size - 1)
        )
        try:
            res = await query.execute()
        except APIError as exc:
            # Página más allá del final. Según la respuesta, postgrest-py da uno u otro código.
            if str(exc.code) in {"PGRST103", "416"}:
                res = await self._filtered(f, count="exact").limit(1).execute()
                return [], res.count or 0
            raise
        return res.data, res.count or 0

    async def suggest(self, q: str, limit: int) -> list[dict]:
        res = await (
            self._db.rpc("search_catalog", {"p_query": q})
            .select("slug,name,brand,images,min_price_cents,featured_rank")
            .order("featured_rank", desc=True)
            .limit(limit)
            .execute()
        )
        return res.data

    async def categories(self) -> list[dict]:
        res = await (
            self._db.from_("categories")
            .select("id,slug,name,description,sort_order")
            .order("sort_order")
            .execute()
        )
        return res.data

    async def product_by_slug(self, slug: str) -> dict:
        res = await (
            self._db.from_("products")
            .select(f"{PRODUCT_COLUMNS},variants:product_variants({VARIANT_COLUMNS})")
            .eq("slug", slug)
            .order("price_cents", foreign_table="variants")
            .execute()
        )
        if not res.data:
            raise NotFound("Producto no encontrado")
        return res.data[0]

    async def product_id_by_slug(self, slug: str) -> UUID:
        res = await self._db.from_("products").select("id").eq("slug", slug).execute()
        if not res.data:
            raise NotFound("Producto no encontrado")
        return UUID(res.data[0]["id"])

    async def reviews(self, product_id: UUID, limit: int, offset: int) -> list[dict]:
        res = await (
            self._db.from_("reviews")
            .select(REVIEW_COLUMNS)
            .eq("product_id", str(product_id))
            .order("created_at", desc=True)
            .order("id")
            .range(offset, offset + limit - 1)
            .execute()
        )
        return res.data

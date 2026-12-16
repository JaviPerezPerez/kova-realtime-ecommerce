from typing import Any
from uuid import UUID

from postgrest import AsyncPostgrestClient
from postgrest.exceptions import APIError

from app.core.errors import NotFound
from app.schemas.commerce import OrderStatus

ORDER_COLUMNS = (
    "id,order_number,status,currency,subtotal_cents,shipping_cents,total_cents,tax_cents,"
    "tax_rate_bps,shipping_method,shipping_address,created_at,updated_at"
)
ITEM_COLUMNS = "variant_id,product_name,variant_name,sku,unit_price_cents,quantity,line_total_cents"
ORDER_DETAIL = f"{ORDER_COLUMNS},items:order_items({ITEM_COLUMNS})"


class CartRepository:
    """Opera con el JWT del usuario; el filtro por user_id es redundante con la RLS a propósito."""

    def __init__(self, client: AsyncPostgrestClient, user_id: UUID) -> None:
        self._db = client
        self._user_id = str(user_id)

    async def lines(self) -> list[dict]:
        res = await (
            self._db.from_("cart_items")
            .select(
                "variant_id,quantity,"
                "variant:product_variants(name,price_cents,stock,image_url,is_active,"
                "product:products(id,slug,name,images,is_active))"
            )
            .eq("user_id", self._user_id)
            .order("created_at")
            .order("id")
            .execute()
        )
        return res.data

    async def variant_is_visible(self, variant_id: UUID) -> bool:
        res = await (
            self._db.from_("product_variants")
            .select("id")
            .eq("id", str(variant_id))
            .eq("is_active", True)
            .execute()
        )
        return bool(res.data)

    async def _update(self, variant_id: UUID, quantity: int) -> bool:
        res = await (
            self._db.from_("cart_items")
            .update({"quantity": quantity})
            .eq("user_id", self._user_id)
            .eq("variant_id", str(variant_id))
            .execute()
        )
        return bool(res.data)

    async def set_quantity(self, variant_id: UUID, quantity: int) -> None:
        # No se usa upsert: ON CONFLICT DO UPDATE exigiría permiso de UPDATE
        # sobre user_id y variant_id, y solo se concede sobre quantity.
        if await self._update(variant_id, quantity):
            return
        try:
            await (
                self._db.from_("cart_items")
                .insert({"user_id": self._user_id, "variant_id": str(variant_id), "quantity": quantity})
                .execute()
            )
        except APIError as exc:
            if exc.code != "23505":
                raise
            await self._update(variant_id, quantity)  # otra pestaña insertó antes

    async def remove(self, variant_id: UUID | None = None) -> None:
        query = self._db.from_("cart_items").delete().eq("user_id", self._user_id)
        if variant_id is not None:
            query = query.eq("variant_id", str(variant_id))
        await query.execute()

    async def merge(self, items: list[dict[str, Any]]) -> None:
        await self._db.rpc("merge_guest_cart", {"p_items": items}).execute()


class OrderRepository:
    def __init__(self, client: AsyncPostgrestClient) -> None:
        self._db = client

    async def page(
        self,
        *,
        page: int,
        page_size: int,
        user_id: UUID | None = None,
        status: OrderStatus | None = None,
    ) -> tuple[list[dict], int]:
        def build():
            query = self._db.from_("orders").select(ORDER_DETAIL, count="exact")
            if user_id is not None:
                query = query.eq("user_id", str(user_id))
            if status is not None:
                query = query.eq("status", status.value)
            return query

        start = (page - 1) * page_size
        try:
            res = await (
                build()
                .order("created_at", desc=True)
                .order("id")
                .range(start, start + page_size - 1)
                .execute()
            )
        except APIError as exc:
            if str(exc.code) in {"PGRST103", "416"}:
                res = await build().limit(1).execute()
                return [], res.count or 0
            raise
        return res.data, res.count or 0

    async def get(self, order_id: UUID, *, user_id: UUID | None = None) -> dict:
        query = self._db.from_("orders").select(ORDER_DETAIL).eq("id", str(order_id))
        if user_id is not None:
            query = query.eq("user_id", str(user_id))
        res = await query.execute()
        if not res.data:
            raise NotFound("Pedido no encontrado")
        return res.data[0]

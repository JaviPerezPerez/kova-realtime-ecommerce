from uuid import UUID

from app.core.errors import NotFound
from app.core.security import AuthUser
from app.repositories.commerce import CartRepository, OrderRepository
from app.repositories.db import Database
from app.schemas.catalog import availability_for
from app.schemas.commerce import (
    Cart,
    CartLine,
    CartMerge,
    CheckoutRequest,
    OrderDetail,
    Quote,
)
from app.services import payments


class CartService:
    def __init__(self, repo: CartRepository) -> None:
        self._repo = repo

    async def get(self) -> Cart:
        lines: list[CartLine] = []
        for row in await self._repo.lines():
            variant = row["variant"]
            product = variant["product"] if variant else None
            # Variante o producto desactivados (la RLS se los oculta a un cliente, no a un admin).
            # Hay que borrar la línea, no solo ocultarla: place_order la seguiría viendo
            # y rechazaría todos los checkouts de este usuario.
            if variant is None or product is None or not (variant["is_active"] and product["is_active"]):
                await self._repo.remove(UUID(row["variant_id"]))
                continue
            images = product["images"]
            lines.append(
                CartLine(
                    variant_id=row["variant_id"],
                    product_id=product["id"],
                    product_slug=product["slug"],
                    product_name=product["name"],
                    variant_name=variant["name"],
                    image_url=variant["image_url"] or (images[0] if images else None),
                    unit_price_cents=variant["price_cents"],
                    quantity=row["quantity"],
                    line_total_cents=variant["price_cents"] * row["quantity"],
                    stock=variant["stock"],
                    availability=availability_for(variant["stock"]),
                )
            )
        return Cart(
            items=lines,
            subtotal_cents=sum(line.line_total_cents for line in lines),
            total_quantity=sum(line.quantity for line in lines),
        )

    async def set_item(self, variant_id: UUID, quantity: int) -> Cart:
        if not await self._repo.variant_is_visible(variant_id):
            raise NotFound("Variante no encontrada")
        await self._repo.set_quantity(variant_id, quantity)
        return await self.get()

    async def remove(self, variant_id: UUID | None = None) -> Cart:
        await self._repo.remove(variant_id)
        return await self.get()

    async def merge(self, payload: CartMerge) -> Cart:
        await self._repo.merge([i.model_dump(mode="json") for i in payload.items])
        return await self.get()


class CheckoutService:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def quote(self, user: AuthUser, shipping_method: str) -> Quote:
        res = await self._db.service.rpc(
            "quote_cart", {"p_user_id": str(user.id), "p_shipping_method": shipping_method}
        ).execute()
        return Quote.model_validate(res.data)

    async def place_order(self, user: AuthUser, req: CheckoutRequest) -> OrderDetail:
        # No se consulta el carrito antes de llamar a place_order: en un reintento
        # ya estará vacío, y es la función quien resuelve la idempotencia.
        payment_ref = payments.authorize(req.card)
        res = await self._db.service.rpc(
            "place_order",
            {
                "p_user_id": str(user.id),
                "p_idempotency_key": str(req.idempotency_key),
                "p_shipping_method": req.shipping_method,
                "p_shipping_address": req.shipping_address.model_dump(exclude_none=True),
                "p_payment_ref": payment_ref,
                "p_expected_total_cents": req.expected_total_cents,
            },
        ).execute()
        order = await OrderRepository(self._db.service).get(UUID(res.data["id"]), user_id=user.id)
        return OrderDetail.model_validate(order)

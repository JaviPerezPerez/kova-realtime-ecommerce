from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.api.deps import DB, CurrentUser, PublicClient, UserClient
from app.repositories.commerce import CartRepository, OrderRepository
from app.schemas import commerce as s
from app.services import invoices
from app.services.commerce import CartService, CheckoutService

router = APIRouter()


@router.get("/me", tags=["cuenta"])
async def me(user: CurrentUser, client: UserClient):
    res = await client.from_("profiles").select("id,full_name,role").eq("id", str(user.id)).execute()
    return res.data[0] if res.data else {"id": str(user.id), "full_name": None, "role": "customer"}


# ── Carrito ──────────────────────────────────────────────────────
def _cart(user: CurrentUser, client: UserClient) -> CartService:
    return CartService(CartRepository(client, user.id))


@router.get("/cart", response_model=s.Cart, tags=["carrito"])
async def get_cart(user: CurrentUser, client: UserClient):
    return await _cart(user, client).get()


@router.put("/cart/items/{variant_id}", response_model=s.Cart, tags=["carrito"])
async def set_cart_item(variant_id: UUID, body: s.CartQuantity, user: CurrentUser, client: UserClient):
    return await _cart(user, client).set_item(variant_id, body.quantity)


@router.delete("/cart/items/{variant_id}", response_model=s.Cart, tags=["carrito"])
async def remove_cart_item(variant_id: UUID, user: CurrentUser, client: UserClient):
    return await _cart(user, client).remove(variant_id)


@router.delete("/cart", response_model=s.Cart, tags=["carrito"])
async def clear_cart(user: CurrentUser, client: UserClient):
    return await _cart(user, client).remove()


@router.post("/cart/merge", response_model=s.Cart, tags=["carrito"])
async def merge_cart(body: s.CartMerge, user: CurrentUser, client: UserClient):
    return await _cart(user, client).merge(body)


# ── Checkout ─────────────────────────────────────────────────────
@router.get("/shipping-methods", response_model=list[s.ShippingMethod], tags=["checkout"])
async def shipping_methods(client: PublicClient):
    res = await (
        client.from_("shipping_methods")
        .select("code,name,price_cents,free_over_cents,min_days,max_days")
        .order("price_cents")
        .execute()
    )
    return res.data


@router.post("/checkout/quote", response_model=s.Quote, tags=["checkout"])
async def quote(body: s.QuoteRequest, user: CurrentUser, db: DB):
    return await CheckoutService(db).quote(user, body.shipping_method)


@router.post(
    "/checkout", response_model=s.OrderDetail, status_code=status.HTTP_201_CREATED, tags=["checkout"]
)
async def checkout(body: s.CheckoutRequest, user: CurrentUser, db: DB):
    return await CheckoutService(db).place_order(user, body)


# ── Pedidos del cliente ──────────────────────────────────────────
# Filtran por user_id además de la RLS: un admin ve aquí solo sus propias compras.
@router.get("/orders", response_model=s.OrderPage, tags=["pedidos"])
async def my_orders(
    user: CurrentUser,
    client: UserClient,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
):
    items, total = await OrderRepository(client).page(page=page, page_size=page_size, user_id=user.id)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/orders/{order_id}", response_model=s.OrderDetail, tags=["pedidos"])
async def my_order(order_id: UUID, user: CurrentUser, client: UserClient):
    return await OrderRepository(client).get(order_id, user_id=user.id)


@router.get("/orders/{order_id}/invoice", tags=["pedidos"], response_class=Response)
async def my_invoice(order_id: UUID, user: CurrentUser, client: UserClient):
    order = s.OrderDetail.model_validate(await OrderRepository(client).get(order_id, user_id=user.id))
    return Response(
        invoices.render(order),
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="kova-{order.id}.html"',
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
        },
    )

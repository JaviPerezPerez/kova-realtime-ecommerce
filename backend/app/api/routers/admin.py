from datetime import date
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from postgrest import AsyncPostgrestClient
from postgrest.types import ReturnMethod

from app.api.deps import DB, AdminClient, AdminUser, get_admin_user
from app.core.errors import NotFound, Unprocessable
from app.repositories.catalog import PRODUCT_COLUMNS, VARIANT_COLUMNS
from app.repositories.commerce import OrderRepository
from app.schemas import admin as s
from app.schemas import catalog as c
from app.schemas import commerce as m

# La guarda va en el router: una ruta nueva nace protegida aunque se olvide declararla.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(get_admin_user)])

_PRODUCT_WITH_VARIANTS = f"{PRODUCT_COLUMNS},variants:product_variants({VARIANT_COLUMNS})"


async def _product(client: AsyncPostgrestClient, product_id: UUID | str) -> dict:
    res = await (
        client.from_("products")
        .select(_PRODUCT_WITH_VARIANTS)
        .eq("id", str(product_id))
        .order("price_cents", foreign_table="variants")
        .execute()
    )
    if not res.data:
        raise NotFound("Producto no encontrado")
    return res.data[0]


async def _patch(client: AsyncPostgrestClient, table: str, row_id: UUID, body: Any) -> None:
    changes = body.model_dump(mode="json", exclude_unset=True)
    if not changes:
        raise Unprocessable("No hay ningún campo que actualizar")
    res = await client.from_(table).update(changes).eq("id", str(row_id)).execute()
    if not res.data:
        raise NotFound()


async def _delete(client: AsyncPostgrestClient, table: str, row_id: UUID) -> None:
    res = await client.from_(table).delete().eq("id", str(row_id)).execute()
    if not res.data:
        raise NotFound()


@router.get("/dashboard", response_model=s.Dashboard)
async def dashboard(
    user: AdminUser,
    db: DB,
    date_from: Annotated[date, Query(alias="from")] = date(2025, 7, 1),
    date_to: Annotated[date, Query(alias="to")] = date(2025, 9, 30),
):
    if date_from > date_to:
        raise Unprocessable("'from' no puede ser posterior a 'to'")
    res = await db.service.rpc(
        "admin_dashboard",
        {"p_actor_id": str(user.id), "p_from": date_from.isoformat(), "p_to": date_to.isoformat()},
    ).execute()
    return res.data


# ── Categorías ───────────────────────────────────────────────────
@router.post("/categories", response_model=c.Category, status_code=status.HTTP_201_CREATED)
async def create_category(body: s.CategoryCreate, client: AdminClient):
    res = await client.from_("categories").insert(body.model_dump()).execute()
    return res.data[0]


@router.patch("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def update_category(category_id: UUID, body: s.CategoryUpdate, client: AdminClient):
    await _patch(client, "categories", category_id, body)


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(category_id: UUID, client: AdminClient):
    await _delete(client, "categories", category_id)


# ── Productos ────────────────────────────────────────────────────
@router.get("/products", response_model=list[c.ProductDetail])
async def list_products(client: AdminClient):
    res = await (
        client.from_("products")
        .select(_PRODUCT_WITH_VARIANTS)
        .order("created_at", desc=True)
        .order("id")
        .order("price_cents", foreign_table="variants")
        .execute()
    )
    return res.data


@router.get("/products/{product_id}", response_model=c.ProductDetail)
async def get_product(product_id: UUID, client: AdminClient):
    return await _product(client, product_id)


@router.post("/products", response_model=c.ProductDetail, status_code=status.HTTP_201_CREATED)
async def create_product(body: s.ProductCreate, client: AdminClient):
    res = await client.from_("products").insert(body.model_dump(mode="json")).execute()
    return await _product(client, res.data[0]["id"])


@router.patch("/products/{product_id}", response_model=c.ProductDetail)
async def update_product(product_id: UUID, body: s.ProductUpdate, client: AdminClient):
    await _patch(client, "products", product_id, body)
    return await _product(client, product_id)


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(product_id: UUID, client: AdminClient):
    # Si alguna variante aparece en un pedido, la FK lo impide (409): se desactiva en su lugar.
    await _delete(client, "products", product_id)


# ── Variantes e inventario ───────────────────────────────────────
@router.post(
    "/products/{product_id}/variants",
    response_model=c.ProductDetail,
    status_code=status.HTTP_201_CREATED,
)
async def create_variant(product_id: UUID, body: s.VariantCreate, client: AdminClient):
    await _product(client, product_id)
    payload = {**body.model_dump(), "product_id": str(product_id)}
    await client.from_("product_variants").insert(payload, returning=ReturnMethod.minimal).execute()
    return await _product(client, product_id)


@router.patch("/variants/{variant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def update_variant(variant_id: UUID, body: s.VariantUpdate, client: AdminClient):
    await _patch(client, "product_variants", variant_id, body)


@router.delete("/variants/{variant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_variant(variant_id: UUID, client: AdminClient):
    await _delete(client, "product_variants", variant_id)


@router.post("/variants/{variant_id}/stock", response_model=c.Variant)
async def adjust_stock(variant_id: UUID, body: s.StockAdjustment, user: AdminUser, db: DB):
    res = await db.service.rpc(
        "adjust_stock",
        {"p_actor_id": str(user.id), "p_variant_id": str(variant_id), "p_delta": body.delta},
    ).execute()
    return res.data


# ── Pedidos ──────────────────────────────────────────────────────
@router.get("/orders", response_model=m.OrderPage)
async def list_orders(
    client: AdminClient,
    status_filter: Annotated[m.OrderStatus | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    items, total = await OrderRepository(client).page(page=page, page_size=page_size, status=status_filter)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.patch("/orders/{order_id}/status", response_model=m.OrderDetail)
async def change_status(order_id: UUID, body: s.StatusChange, user: AdminUser, db: DB):
    await db.service.rpc(
        "transition_order",
        {"p_actor_id": str(user.id), "p_order_id": str(order_id), "p_new_status": body.status.value},
    ).execute()
    return await OrderRepository(db.service).get(order_id)

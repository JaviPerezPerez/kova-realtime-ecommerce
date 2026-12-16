from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.schemas.catalog import Availability


class _Input(BaseModel):
    # extra="forbid": un cliente que intente colar `price_cents` recibe un 422.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ── Carrito ──────────────────────────────────────────────────────
class CartLine(BaseModel):
    variant_id: UUID
    product_id: UUID
    product_slug: str
    product_name: str
    variant_name: str
    image_url: str | None
    unit_price_cents: int
    quantity: int
    line_total_cents: int
    stock: int
    availability: Availability


class Cart(BaseModel):
    items: list[CartLine]
    subtotal_cents: int
    total_quantity: int


class CartQuantity(_Input):
    quantity: int = Field(ge=1, le=99)


class GuestCartItem(_Input):
    variant_id: UUID
    quantity: int = Field(ge=1, le=99)


class CartMerge(_Input):
    items: list[GuestCartItem] = Field(max_length=100)


# ── Checkout ─────────────────────────────────────────────────────
class ShippingMethod(BaseModel):
    code: str
    name: str
    price_cents: int
    free_over_cents: int | None
    min_days: int
    max_days: int


class QuoteRequest(_Input):
    shipping_method: str = Field(max_length=40)


class QuoteLine(BaseModel):
    variant_id: UUID
    product_name: str
    variant_name: str
    sku: str
    unit_price_cents: int
    quantity: int
    line_total_cents: int
    available: int


class Quote(BaseModel):
    items: list[QuoteLine]
    currency: str
    subtotal_cents: int
    shipping_cents: int
    total_cents: int
    tax_cents: int
    tax_rate_bps: int


class Address(_Input):
    full_name: str = Field(min_length=2, max_length=120)
    line1: str = Field(min_length=3, max_length=200)
    line2: str | None = Field(None, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    province: str | None = Field(None, max_length=100)
    postal_code: str = Field(min_length=3, max_length=12, pattern=r"^[A-Za-z0-9 -]+$")
    country: str = Field(pattern=r"^[A-Z]{2}$")
    phone: str | None = Field(None, max_length=30)


class Card(_Input):
    number: SecretStr
    exp_month: int = Field(ge=1, le=12)
    exp_year: int = Field(ge=2000, le=2100)
    cvc: SecretStr


class CheckoutRequest(_Input):
    idempotency_key: UUID
    shipping_method: str = Field(max_length=40)
    shipping_address: Address
    card: Card
    expected_total_cents: int = Field(ge=0)


# ── Pedidos ──────────────────────────────────────────────────────
class OrderStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class OrderItem(BaseModel):
    variant_id: UUID
    product_name: str
    variant_name: str
    sku: str
    unit_price_cents: int
    quantity: int
    line_total_cents: int


class Order(BaseModel):
    id: UUID
    order_number: str
    status: OrderStatus
    currency: str
    subtotal_cents: int
    shipping_cents: int
    total_cents: int
    tax_cents: int
    tax_rate_bps: int
    shipping_method: str
    shipping_address: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class OrderDetail(Order):
    items: list[OrderItem]


class OrderPage(BaseModel):
    items: list[OrderDetail]
    total: int
    page: int
    page_size: int

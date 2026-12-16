from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.commerce import OrderStatus

_SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class _Patch(_Input):
    @model_validator(mode="after")
    def _reject_explicit_nulls(self):
        for name in self.model_fields_set:
            if getattr(self, name) is None and name not in type(self)._nullable_fields():
                raise ValueError(f"'{name}' no puede ser null")
        return self

    @classmethod
    def _nullable_fields(cls) -> set[str]:
        return set()


class CategoryCreate(_Input):
    slug: str = Field(pattern=_SLUG, max_length=80)
    name: str = Field(min_length=1, max_length=80)
    description: str | None = None
    sort_order: int = 0


class CategoryUpdate(_Patch):
    slug: str | None = Field(None, pattern=_SLUG, max_length=80)
    name: str | None = Field(None, min_length=1, max_length=80)
    description: str | None = None
    sort_order: int | None = None

    @classmethod
    def _nullable_fields(cls) -> set[str]:
        return {"description"}


class ProductCreate(_Input):
    category_id: UUID
    slug: str = Field(pattern=_SLUG, max_length=160)
    name: str = Field(min_length=1, max_length=160)
    brand: str = Field(min_length=1, max_length=120)
    tagline: str | None = Field(None, max_length=240)
    description: str = ""
    specs: dict[str, str] = {}
    images: list[str] = Field(default=[], max_length=20)
    is_active: bool = True
    featured_rank: int = 0


class ProductUpdate(_Patch):
    category_id: UUID | None = None
    slug: str | None = Field(None, pattern=_SLUG, max_length=160)
    name: str | None = Field(None, min_length=1, max_length=160)
    brand: str | None = Field(None, min_length=1, max_length=120)
    tagline: str | None = Field(None, max_length=240)
    description: str | None = None
    specs: dict[str, str] | None = None
    images: list[str] | None = Field(None, max_length=20)
    is_active: bool | None = None
    featured_rank: int | None = None

    @classmethod
    def _nullable_fields(cls) -> set[str]:
        return {"tagline"}


class VariantCreate(_Input):
    sku: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    options: dict[str, str] = {}
    price_cents: int = Field(gt=0, le=100_000_000)
    stock: int = Field(0, ge=0, le=1_000_000)
    image_url: str | None = None
    is_active: bool = True


class VariantUpdate(_Patch):
    # Sin `stock`: el inventario solo se mueve por deltas (StockAdjustment).
    sku: str | None = Field(None, min_length=1, max_length=80)
    name: str | None = Field(None, min_length=1, max_length=160)
    options: dict[str, str] | None = None
    price_cents: int | None = Field(None, gt=0, le=100_000_000)
    image_url: str | None = None
    is_active: bool | None = None

    @classmethod
    def _nullable_fields(cls) -> set[str]:
        return {"image_url"}


class StockAdjustment(_Input):
    delta: int = Field(ge=-1_000_000, le=1_000_000)


class StatusChange(_Input):
    status: OrderStatus


class MonthlySales(BaseModel):
    month: str
    orders: int
    revenue_cents: int


class LowStockItem(BaseModel):
    variant_id: UUID
    sku: str
    product_name: str
    variant_name: str
    stock: int


class Dashboard(BaseModel):
    from_: date = Field(alias="from")
    to: date
    revenue_cents: int
    orders_count: int
    average_order_cents: int
    orders_this_month: int
    by_status: dict[OrderStatus, int]
    by_month: list[MonthlySales]
    low_stock: list[LowStockItem]

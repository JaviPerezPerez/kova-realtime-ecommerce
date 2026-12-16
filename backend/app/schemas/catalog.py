from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field

LOW_STOCK_THRESHOLD = 5


class Availability(StrEnum):
    IN_STOCK = "in_stock"
    LOW_STOCK = "low_stock"
    OUT_OF_STOCK = "out_of_stock"


def availability_for(stock: int) -> Availability:
    if stock <= 0:
        return Availability.OUT_OF_STOCK
    if stock < LOW_STOCK_THRESHOLD:
        return Availability.LOW_STOCK
    return Availability.IN_STOCK


class Sort(StrEnum):
    RELEVANCE = "relevance"
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"
    NEWEST = "newest"


class CatalogFilters(BaseModel):
    q: str | None = Field(None, max_length=100)
    category: str | None = Field(None, max_length=80)
    min_price_cents: int | None = Field(None, ge=0, le=100_000_000)
    max_price_cents: int | None = Field(None, ge=0, le=100_000_000)
    in_stock: bool = False
    min_rating: float | None = Field(None, ge=0, le=5)
    sort: Sort = Sort.RELEVANCE
    page: int = Field(1, ge=1, le=10_000)
    page_size: int = Field(24, ge=1, le=60)


class Category(BaseModel):
    id: UUID
    slug: str
    name: str
    description: str | None
    sort_order: int


class CatalogItem(BaseModel):
    id: UUID
    category_slug: str
    slug: str
    name: str
    brand: str
    tagline: str | None
    images: list[str]
    rating_avg: float
    rating_count: int
    created_at: datetime
    min_price_cents: int
    max_price_cents: int
    total_stock: int

    @computed_field
    @property
    def availability(self) -> Availability:
        return availability_for(self.total_stock)


class CatalogPage(BaseModel):
    items: list[CatalogItem]
    total: int
    page: int
    page_size: int


class Suggestion(BaseModel):
    slug: str
    name: str
    brand: str
    images: list[str]
    min_price_cents: int


class Variant(BaseModel):
    id: UUID
    sku: str
    name: str
    options: dict[str, str]
    price_cents: int
    stock: int
    image_url: str | None
    is_active: bool

    @computed_field
    @property
    def availability(self) -> Availability:
        return availability_for(self.stock if self.is_active else 0)


class ProductDetail(BaseModel):
    id: UUID
    category_id: UUID
    slug: str
    name: str
    brand: str
    tagline: str | None
    description: str
    specs: dict[str, Any]
    images: list[str]
    is_active: bool
    featured_rank: int
    rating_avg: float
    rating_count: int
    created_at: datetime
    variants: list[Variant]


class Review(BaseModel):
    id: UUID
    author_name: str
    rating: int
    title: str | None
    body: str
    created_at: datetime


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    rating: int = Field(ge=1, le=5)
    title: str | None = Field(None, max_length=120)
    body: str = Field(min_length=1, max_length=4000)

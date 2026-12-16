"""Seed de demostración: catálogo, clientes, pedidos y reseñas de julio a septiembre de 2025.

Es determinista e idempotente: los ids son UUIDv5 y todo se inserta con
ON CONFLICT DO NOTHING, así que volver a ejecutarlo no duplica nada ni
restaura el stock que se haya vendido desde entonces.
"""

import asyncio
import random
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from app.core.config import Settings
from app.core.errors import ServiceUnavailable
from app.repositories.db import Database
from app.services import demo_data as data

_NAMESPACE = uuid.UUID("6b6f7661-0000-4000-8000-000000000000")
_FIRST_ORDER = datetime(2025, 7, 1, 7, tzinfo=UTC)
_LAST_ORDER = datetime(2025, 9, 28, 19, tzinfo=UTC)
_CUTOFF = datetime(2025, 9, 30, 18, tzinfo=UTC)
_ORDER_COUNT = 110
_TAX_BPS = 2100


def _id(*parts: object) -> str:
    return str(uuid.uuid5(_NAMESPACE, ":".join(map(str, parts))))


def build_dataset() -> dict[str, list[dict[str, Any]]]:
    rng = random.Random(2025)
    out: dict[str, list[dict[str, Any]]] = {
        k: [] for k in ("categories", "products", "product_variants", "orders", "order_items", "reviews")
    }
    catalog_date = datetime(2025, 6, 9, 9, tzinfo=UTC)

    for order, (slug, name, description) in enumerate(data.CATEGORIES):
        out["categories"].append({
            "id": _id("category", slug), "slug": slug, "name": name, "description": description,
            "sort_order": order, "created_at": catalog_date.isoformat(), "updated_at": catalog_date.isoformat(),
        })

    sellable: list[dict[str, Any]] = []
    for index, product in enumerate(data.PRODUCTS):
        slug = product["slug"]
        created = (catalog_date + timedelta(days=index)).isoformat()
        out["products"].append({
            "id": _id("product", slug), "category_id": _id("category", product["category"]),
            "slug": slug, "name": product["name"], "brand": product["brand"], "tagline": product["tagline"],
            "description": product["description"], "specs": product["specs"],
            "images": [f"/images/products/{slug}{view}.svg" for view in ("", "-2", "-3")], "featured_rank": len(data.PRODUCTS) - index,
            "created_at": created, "updated_at": created,
        })
        for n, (name, options, price, stock) in enumerate(product["variants"], start=1):
            variant = {
                "id": _id("variant", slug, n), "product_id": _id("product", slug),
                "sku": f"{slug.upper()}-{n:02d}", "name": name, "options": options,
                "price_cents": price, "stock": stock, "created_at": created, "updated_at": created,
            }
            out["product_variants"].append(variant)
            sellable.append({**variant, "product_name": product["name"]})

    span = (_LAST_ORDER - _FIRST_ORDER).total_seconds()
    moments = sorted(_FIRST_ORDER + timedelta(seconds=rng.uniform(0, span)) for _ in range(_ORDER_COUNT))
    reviewed: set[tuple[int, str]] = set()

    for n, created in enumerate(moments):
        customer = rng.randrange(len(data.CUSTOMERS))
        age = (_CUTOFF - created).days
        if rng.random() < 0.06:
            status = "cancelled"
        elif age > 9:
            status = "delivered"
        elif age > 5:
            status = "shipped"
        elif age > 3:
            status = "confirmed"
        else:
            status = "pending"

        lines = rng.sample(sellable, k=rng.choices([1, 2, 3], weights=[6, 3, 1])[0])
        order_id = _id("order", n)
        subtotal = 0
        for variant in lines:
            quantity = 1 if variant["price_cents"] > 15000 else rng.randint(1, 2)
            subtotal += variant["price_cents"] * quantity
            out["order_items"].append({
                "id": _id("order-item", n, variant["sku"]), "order_id": order_id, "variant_id": variant["id"],
                "product_name": variant["product_name"], "variant_name": variant["name"], "sku": variant["sku"],
                "unit_price_cents": variant["price_cents"], "quantity": quantity,
            })

            key = (customer, variant["product_id"])
            written = created + timedelta(days=rng.randint(7, 14))
            if status == "delivered" and key not in reviewed and written < _CUTOFF and rng.random() < 0.55:
                reviewed.add(key)
                rating, title, body = rng.choice(data.REVIEWS)
                out["reviews"].append({
                    "id": _id("review", customer, variant["product_id"]), "product_id": variant["product_id"],
                    "user_id": _id("customer", customer), "rating": rating, "title": title, "body": body,
                    "created_at": written.isoformat(), "updated_at": written.isoformat(),
                })

        shipping = 0 if subtotal >= 10000 else 495
        total = subtotal + shipping
        city, postal_code = data.CITIES[customer % len(data.CITIES)]
        updated = min(created + timedelta(days=min(age, 6)), _CUTOFF)
        out["orders"].append({
            "id": order_id, "order_number": f"KV-{5001 + n}", "user_id": _id("customer", customer),
            "status": status, "currency": "EUR", "subtotal_cents": subtotal, "shipping_cents": shipping,
            "total_cents": total, "tax_cents": round(total * _TAX_BPS / (10000 + _TAX_BPS)),
            "tax_rate_bps": _TAX_BPS, "shipping_method": "standard",
            "shipping_address": {
                "full_name": data.CUSTOMERS[customer], "line1": f"Calle de ejemplo, {10 + customer}",
                "city": city, "postal_code": postal_code, "country": "ES",
            },
            "payment_ref": f"demo_{n:04d}", "idempotency_key": _id("idempotency", n),
            "created_at": created.isoformat(), "updated_at": updated.isoformat(),
        })
    return out


class DemoSeeder:
    def __init__(self, settings: Settings, db: Database, http: httpx.AsyncClient) -> None:
        self._settings = settings
        self._db = db
        self._http = http

    async def _ensure_customer(self, index: int, name: str) -> None:
        user_id = _id("customer", index)
        existing = await self._db.service.from_("profiles").select("id").eq("id", user_id).execute()
        if existing.data:
            return
        res = await self._http.post(
            f"{self._settings.base_url}/auth/v1/admin/users",
            headers={"apikey": self._settings.supabase_secret_key.get_secret_value()},
            json={
                "id": user_id,
                "email": f"cliente{index + 1:02d}@demo.kova.example",
                # Nadie inicia sesión con estas cuentas: la contraseña es aleatoria y se descarta.
                "password": secrets.token_urlsafe(32),
                "email_confirm": True,
                "user_metadata": {"full_name": name},
            },
        )
        if res.is_error:
            raise ServiceUnavailable(f"Supabase Auth no pudo crear un cliente de demostración ({res.status_code})")

    async def run(self) -> dict[str, int]:
        await asyncio.gather(*(self._ensure_customer(i, n) for i, n in enumerate(data.CUSTOMERS)))
        dataset = build_dataset()
        # El orden respeta las claves foráneas.
        for table, rows in dataset.items():
            await (
                self._db.service.from_(table)
                .upsert(rows, on_conflict="id", ignore_duplicates=True)
                .execute()
            )
        return {"customers": len(data.CUSTOMERS), **{t: len(r) for t, r in dataset.items()}}

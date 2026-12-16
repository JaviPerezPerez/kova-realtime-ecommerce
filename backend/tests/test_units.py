import time
import uuid
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.errors import PaymentDeclined, Unprocessable
from app.main import app
from app.realtime.hub import Connection, Hub
from app.repositories.db import Database
from app.schemas.catalog import Availability, availability_for
from app.schemas.commerce import Card, OrderDetail
from app.services import invoices, payments
from app.services.demo_seed import build_dataset


# ── Disponibilidad ───────────────────────────────────────────────
@pytest.mark.parametrize(
    ("stock", "expected"),
    [(0, Availability.OUT_OF_STOCK), (1, Availability.LOW_STOCK), (4, Availability.LOW_STOCK), (5, Availability.IN_STOCK)],
)
def test_availability(stock, expected):
    assert availability_for(stock) == expected


# ── Pagos ────────────────────────────────────────────────────────
def card(number="4242 4242 4242 4242", month=12, year=2030, cvc="123") -> Card:
    return Card(number=number, exp_month=month, exp_year=year, cvc=cvc)


def test_approved_card():
    assert payments.authorize(card()).startswith("sim_")


@pytest.mark.parametrize("number", ["4000000000000002", "4000000000009995", "4012888888881881"])
def test_declined_or_non_test_cards(number):
    with pytest.raises(PaymentDeclined):
        payments.authorize(card(number))


@pytest.mark.parametrize("bad", [card("4242424242424241"), card("abcd"), card(cvc="1"), card(month=8, year=2025)])
def test_invalid_cards(bad):
    with pytest.raises(Unprocessable):
        payments.authorize(bad, today=date(2025, 9, 15))


# ── Aislamiento de credenciales ──────────────────────────────────
async def test_concurrent_callers_never_share_headers():
    db = Database(get_settings())
    async with db.as_caller("token-de-ana") as ana, db.as_caller("token-de-bruno") as bruno:
        async with db.as_caller(None) as anon:
            assert ana.session is not bruno.session
            assert ana.session.headers["authorization"] == "Bearer token-de-ana"
            assert bruno.session.headers["authorization"] == "Bearer token-de-bruno"
            assert "authorization" not in anon.session.headers
            assert "authorization" not in db.service.session.headers
    await db.aclose()


# ── Reparto de eventos ───────────────────────────────────────────
def drain(conn: Connection) -> list:
    out = []
    while not conn.queue.empty():
        out.append(conn.queue.get_nowait())
    return out


def test_stock_events_reach_only_subscribers():
    hub, watching, elsewhere = Hub(), Connection(None), Connection(None)
    watching.product_ids = {"p1"}
    elsewhere.product_ids = {"p2"}
    hub.add(watching)
    hub.add(elsewhere)
    hub.dispatch_change("product_variants", {"id": "v1", "product_id": "p1", "stock": 3, "is_active": True})
    assert [m["stock"] for m in drain(watching)] == [3]
    assert drain(elsewhere) == []


def test_inactive_variants_do_not_leak_their_stock():
    hub, conn = Hub(), Connection(None)
    conn.product_ids = {"p1"}
    hub.add(conn)
    hub.dispatch_change("product_variants", {"id": "v1", "product_id": "p1", "stock": 900, "is_active": False})
    assert drain(conn)[0]["stock"] == 0


def test_order_events_reach_only_the_owner_and_carry_no_private_fields():
    hub, owner, other, expired, anon = Hub(), *(Connection(None) for _ in range(4))
    ana, bruno = uuid.uuid4(), uuid.uuid4()
    owner.authenticate(ana, int(time.time()) + 60)
    other.authenticate(bruno, int(time.time()) + 60)
    expired.authenticate(ana, int(time.time()) - 1)
    for c in (owner, other, expired, anon):
        hub.add(c)
    hub.dispatch_change("orders", {
        "id": "o1", "order_number": "KV-1", "status": "shipped", "user_id": str(ana),
        "payment_ref": "secreto", "shipping_address": {"line1": "privado"},
    })
    assert drain(owner) == [{"type": "order_status", "order_id": "o1", "order_number": "KV-1", "status": "shipped"}]
    assert drain(other) == drain(expired) == drain(anon) == []


# ── API ──────────────────────────────────────────────────────────
@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_every_admin_route_requires_authentication(client):
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        if not path.startswith("/api/v1/admin"):
            continue
        for method in operations:
            url = path
            for name in ("category_id", "product_id", "variant_id", "order_id"):
                url = url.replace("{%s}" % name, str(uuid.uuid4()))
            assert client.request(method, url, json={}).status_code == 401, f"{method.upper()} {path}"
            checked += 1
    assert checked >= 14


@pytest.mark.parametrize(
    "path", ["/api/v1/cart", "/api/v1/orders", "/api/v1/me", f"/api/v1/orders/{uuid.uuid4()}/invoice"]
)
def test_private_routes_require_authentication(client, path):
    assert client.get(path).status_code == 401


def test_validation_errors_do_not_echo_the_card_number(client):
    from app.api.deps import get_current_user
    from app.core.security import AuthUser

    app.dependency_overrides[get_current_user] = lambda: AuthUser(uuid.uuid4(), "t", 0)
    try:
        res = client.post("/api/v1/checkout", json={"card": {"number": "4242424242424242", "cvc": "987"}})
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 422
    assert "4242424242424242" not in res.text and "987" not in res.text


def test_seed_endpoint_is_hidden_when_disabled(client):
    assert client.post("/api/v1/demo/seed").status_code == 404


# ── Factura ──────────────────────────────────────────────────────
def test_invoice_escapes_user_content():
    now = datetime(2025, 9, 10, tzinfo=UTC)
    order = OrderDetail(
        id=uuid.uuid4(), order_number="KV-1", status="pending", currency="EUR",
        subtotal_cents=123456, shipping_cents=0, total_cents=123456, tax_cents=21426, tax_rate_bps=2100,
        shipping_method="standard", created_at=now, updated_at=now, items=[],
        shipping_address={"full_name": "<script>alert(1)</script>", "line1": "C/ Mayor 1"},
    )
    html = invoices.render(order)
    assert "<script>alert(1)" not in html and "&lt;script&gt;" in html
    assert "1.234,56 €" in html


# ── Seed ─────────────────────────────────────────────────────────
def test_seed_dataset_shape():
    ds = build_dataset()
    assert len(ds["products"]) == 16
    assert len(ds["orders"]) == 110
    assert len(ds["reviews"]) > 20
    assert ds == build_dataset()


def test_seed_dates_stay_inside_the_project_window():
    low, high = datetime(2025, 6, 1, tzinfo=UTC), datetime(2025, 9, 30, 23, 59, 59, tzinfo=UTC)
    for table, rows in build_dataset().items():
        for row in rows:
            for field in ("created_at", "updated_at"):
                if field in row:
                    assert low <= datetime.fromisoformat(row[field]) <= high, (table, field, row[field])


def test_seed_totals_are_consistent():
    ds = build_dataset()
    for order in ds["orders"]:
        lines = [i for i in ds["order_items"] if i["order_id"] == order["id"]]
        assert order["subtotal_cents"] == sum(i["unit_price_cents"] * i["quantity"] for i in lines)
        assert order["total_cents"] == order["subtotal_cents"] + order["shipping_cents"]

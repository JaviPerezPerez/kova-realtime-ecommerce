"""Ataques contra la autorización: por la API y directamente contra PostgREST.

La clave pública de Supabase viaja en el bundle, así que cualquiera puede hablar
con PostgREST sin pasar por FastAPI. La RLS tiene que aguantar sola.
"""

import uuid

import jwt
import pytest

from .conftest import order_body


@pytest.fixture
def victim(stack, admin):
    user = stack.user("Víctima")
    item = stack.item(admin)
    stack.add(user, item)
    res = stack.call(user, "POST", "/checkout", json=order_body(5000))
    assert res.status_code == 201, res.text
    stack.add(user, item)
    return user, item, res.json()


# ── Escalada de privilegios ──────────────────────────────────────
def test_role_in_signup_metadata_is_ignored(stack):
    user = stack.user(metadata={"role": "admin"})
    assert stack.call(user, "GET", "/me").json()["role"] == "customer"


def test_user_cannot_promote_themselves(stack, customer):
    res = stack.direct(customer, "PATCH", f"profiles?id=eq.{customer.id}", json={"role": "admin"})
    assert res.status_code == 403
    assert stack.call(customer, "GET", "/me").json()["role"] == "customer"


def test_demotion_applies_to_tokens_already_issued(stack):
    user = stack.user(admin=True)
    assert stack.call(user, "GET", "/admin/orders").status_code == 200
    stack.service("PATCH", f"profiles?id=eq.{user.id}", json={"role": "customer"}).raise_for_status()
    assert stack.call(user, "GET", "/admin/orders").status_code == 403


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/admin/dashboard"), ("GET", "/admin/orders"), ("GET", "/admin/products"), ("DELETE", f"/admin/products/{uuid.uuid4()}")],
)
def test_admin_routes_reject_customers_and_guests(stack, customer, method, path):
    assert stack.call(customer, method, path).status_code == 403
    assert stack.call(None, method, path).status_code == 401


# ── Tokens ───────────────────────────────────────────────────────
def test_unsigned_token(stack, customer):
    claims = jwt.decode(customer.token, options={"verify_signature": False})
    forged = jwt.encode(claims, key=None, algorithm="none")
    res = stack.http.get(stack.api + "/me", headers={"Authorization": f"Bearer {forged}"})
    assert res.status_code == 401


def test_hs256_token_with_a_real_kid(stack, customer):
    claims = jwt.decode(customer.token, options={"verify_signature": False})
    kid = jwt.get_unverified_header(customer.token)["kid"]
    forged = jwt.encode(claims, key="x" * 64, algorithm="HS256", headers={"kid": kid})
    res = stack.http.get(stack.api + "/me", headers={"Authorization": f"Bearer {forged}"})
    assert res.status_code == 401


# ── Datos ajenos ─────────────────────────────────────────────────
@pytest.mark.parametrize("table", ["orders", "order_items", "cart_items", "profiles"])
def test_rls_hides_other_peoples_rows(stack, customer, victim, table):
    owner, _, order = victim
    column, value = {"orders": ("user_id", owner.id), "order_items": ("order_id", order["id"]), "cart_items": ("user_id", owner.id), "profiles": ("id", owner.id)}[table]
    res = stack.direct(customer, "GET", f"{table}?{column}=eq.{value}")
    assert res.status_code == 200 and res.json() == []


def test_cannot_read_or_download_someone_elses_order(stack, customer, victim):
    _, _, order = victim
    assert stack.call(customer, "GET", f"/orders/{order['id']}").status_code == 404
    assert stack.call(customer, "GET", f"/orders/{order['id']}/invoice").status_code == 404


def test_cannot_empty_someone_elses_cart(stack, customer, victim):
    owner, _, _ = victim
    stack.direct(customer, "DELETE", f"cart_items?user_id=eq.{owner.id}")
    assert stack.call(owner, "GET", "/cart").json()["total_quantity"] == 1


def test_review_author_ids_are_not_readable(stack):
    assert stack.direct(None, "GET", "reviews?select=user_id").status_code in (401, 403)


# ── Saltarse la API ──────────────────────────────────────────────
@pytest.mark.parametrize(
    ("function", "args"),
    [
        ("place_order", {"p_user_id": str(uuid.uuid4()), "p_idempotency_key": str(uuid.uuid4()), "p_shipping_method": "pickup", "p_shipping_address": {}, "p_payment_ref": "free", "p_expected_total_cents": 0}),
        ("adjust_stock", {"p_actor_id": str(uuid.uuid4()), "p_variant_id": str(uuid.uuid4()), "p_delta": 1000}),
        ("transition_order", {"p_actor_id": str(uuid.uuid4()), "p_order_id": str(uuid.uuid4()), "p_new_status": "delivered"}),
        ("quote_cart", {"p_user_id": str(uuid.uuid4()), "p_shipping_method": "pickup"}),
        ("admin_dashboard", {"p_actor_id": str(uuid.uuid4()), "p_from": "2025-07-01", "p_to": "2025-09-30"}),
    ],
)
def test_privileged_functions_are_not_callable(stack, customer, function, args):
    assert stack.direct(customer, "POST", f"rpc/{function}", json=args).status_code == 403
    assert stack.direct(None, "POST", f"rpc/{function}", json=args).status_code in (401, 403)


def test_cannot_mark_own_order_as_delivered(stack, victim):
    owner, _, order = victim
    res = stack.direct(owner, "PATCH", f"orders?id=eq.{order['id']}", json={"status": "delivered"})
    assert res.status_code == 403


def test_cannot_change_a_price(stack, customer, victim):
    _, item, _ = victim
    stack.direct(customer, "PATCH", f"product_variants?id=eq.{item.variant_id}", json={"price_cents": 1})
    rows = stack.service("GET", f"product_variants?select=price_cents&id=eq.{item.variant_id}").json()
    assert rows[0]["price_cents"] == 5000


def test_not_even_an_admin_can_write_stock_without_the_row_lock(stack, admin, victim):
    _, item, _ = victim
    res = stack.direct(admin, "PATCH", f"product_variants?id=eq.{item.variant_id}", json={"stock": 999})
    assert res.status_code == 403


def test_cannot_review_without_a_delivered_order(stack, victim):
    owner, item, _ = victim
    res = stack.call(owner, "POST", f"/products/{item.slug}/reviews", json={"rating": 5, "body": "todavía no lo tengo"})
    assert res.status_code == 403


def test_cannot_sign_a_review_as_someone_else(stack, customer, victim):
    _, item, _ = victim
    res = stack.direct(customer, "POST", "reviews", json={"product_id": item.product_id, "rating": 5, "body": "x", "author_name": "Kova oficial"})
    assert res.status_code == 403

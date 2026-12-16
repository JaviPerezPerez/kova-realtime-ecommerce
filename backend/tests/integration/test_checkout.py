"""El recorrido del dinero: cotización, pago, stock, idempotencia, estados y concurrencia."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import httpx
import pytest

from .conftest import order_body


def _buy(stack, admin, user, *, quantity=1, stock=10):
    item = stack.item(admin, stock=stock)
    stack.add(user, item, quantity)
    res = stack.call(user, "POST", "/checkout", json=order_body(5000 * quantity))
    assert res.status_code == 201, res.text
    return item, res.json()


def _move(stack, admin, order, status):
    return stack.call(admin, "PATCH", f"/admin/orders/{order['id']}/status", json={"status": status})


def test_totals_are_computed_by_the_server(stack, admin, customer):
    stack.add(customer, stack.item(admin, price=2000), quantity=2)
    res = stack.call(customer, "POST", "/checkout/quote", json={"shipping_method": "express"})
    quote = res.json()
    assert (quote["subtotal_cents"], quote["shipping_cents"], quote["total_cents"]) == (4000, 995, 4995)


def test_client_cannot_send_a_price(stack, admin, customer):
    item = stack.item(admin)
    res = stack.call(customer, "PUT", f"/cart/items/{item.variant_id}", json={"quantity": 1, "price_cents": 1})
    assert res.status_code == 422


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [(order_body(1), 409, "total_changed"), (order_body(5000, "4000000000000002"), 402, "payment_declined")],
    ids=["total-manipulado", "tarjeta-rechazada"],
)
def test_failed_checkout_touches_nothing(stack, admin, customer, body, status, code):
    item = stack.item(admin)
    stack.add(customer, item)
    res = stack.call(customer, "POST", "/checkout", json=body)
    assert (res.status_code, res.json()["error"]["code"]) == (status, code)
    assert stack.stock(item) == 10
    assert stack.call(customer, "GET", "/cart").json()["total_quantity"] == 1


def test_successful_checkout_decrements_stock_and_empties_the_cart(stack, admin, customer):
    item, order = _buy(stack, admin, customer, quantity=3)
    assert order["status"] == "pending"
    assert stack.stock(item) == 7
    assert stack.call(customer, "GET", "/cart").json()["items"] == []


def test_retry_with_the_same_key_returns_the_same_order(stack, admin, customer):
    item = stack.item(admin)
    stack.add(customer, item)
    body = order_body(5000, key=str(uuid.uuid4()))
    first = stack.call(customer, "POST", "/checkout", json=body)
    second = stack.call(customer, "POST", "/checkout", json=body)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert stack.stock(item) == 9


def test_guest_cart_merge_is_idempotent(stack, admin, customer):
    item = stack.item(admin)
    payload = {"items": [{"variant_id": item.variant_id, "quantity": 2}]}
    for _ in range(2):
        res = stack.call(customer, "POST", "/cart/merge", json=payload)
        assert res.status_code == 200 and res.json()["total_quantity"] == 2


@pytest.mark.parametrize(
    ("path", "illegal"),
    [([], "delivered"), (["confirmed"], "pending"), (["confirmed", "shipped"], "cancelled"), (["cancelled"], "confirmed")],
)
def test_illegal_status_transitions(stack, admin, customer, path, illegal):
    _, order = _buy(stack, admin, customer)
    for status in path:
        assert _move(stack, admin, order, status).status_code == 200
    res = _move(stack, admin, order, illegal)
    assert (res.status_code, res.json()["error"]["code"]) == (409, "invalid_transition")


def test_cancelling_restocks_exactly_once(stack, admin, customer):
    item, order = _buy(stack, admin, customer, quantity=4)
    assert _move(stack, admin, order, "cancelled").status_code == 200
    assert stack.stock(item) == 10
    assert _move(stack, admin, order, "cancelled").status_code == 409
    assert stack.stock(item) == 10


def test_review_is_allowed_once_delivered(stack, admin, customer):
    item, order = _buy(stack, admin, customer)
    for status in ("confirmed", "shipped", "delivered"):
        assert _move(stack, admin, order, status).status_code == 200
    res = stack.call(customer, "POST", f"/products/{item.slug}/reviews", json={"rating": 5, "body": "Impecable"})
    assert res.status_code == 204, res.text
    reviews = stack.call(None, "GET", f"/products/{item.slug}/reviews").json()
    assert [r["author_name"] for r in reviews] == ["Cliente Test"]


def test_stock_adjustment_cannot_go_below_zero(stack, admin):
    item = stack.item(admin, stock=3)
    res = stack.call(admin, "POST", f"/admin/variants/{item.variant_id}/stock", json={"delta": -4})
    assert (res.status_code, res.json()["error"]["code"]) == (409, "insufficient_stock")
    assert stack.stock(item) == 3


def test_simultaneous_buyers_cannot_oversell(stack, admin):
    buyers, units = 30, 5
    item = stack.item(admin, stock=units)
    users = [stack.user() for _ in range(buyers)]
    for user in users:
        stack.add(user, item)

    start = Barrier(buyers)

    def checkout(user):
        with httpx.Client(timeout=60) as http:
            start.wait()
            return http.post(stack.api + "/checkout", headers=user.headers, json=order_body(5000))

    with ThreadPoolExecutor(max_workers=buyers) as pool:
        results = list(pool.map(checkout, users))

    codes = [r.status_code for r in results]
    assert codes.count(201) == units, codes
    assert [r.json()["error"]["code"] for r in results if r.status_code != 201] == ["insufficient_stock"] * (buyers - units)
    assert stack.stock(item) == 0

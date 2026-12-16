"""Regresiones de la auditoría de seguridad (septiembre 2025).

Cada test reprodujo un fallo real antes de su corrección.
"""

import json

import pytest
from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect

from .conftest import order_body


def test_deactivated_product_in_cart_does_not_block_checkout(stack, admin, customer):
    kept, retired = stack.item(admin), stack.item(admin)
    stack.add(customer, kept)
    stack.add(customer, retired)
    res = stack.call(admin, "PATCH", f"/admin/products/{retired.product_id}", json={"is_active": False})
    assert res.status_code == 200

    cart = stack.call(customer, "GET", "/cart").json()
    assert [line["variant_id"] for line in cart["items"]] == [kept.variant_id]
    res = stack.call(customer, "POST", "/checkout", json=order_body(5000))
    assert res.status_code == 201, res.text


def test_deactivated_variant_in_cart_does_not_block_checkout(stack, admin, customer):
    kept, retired = stack.item(admin), stack.item(admin)
    stack.add(customer, kept)
    stack.add(customer, retired)
    res = stack.call(admin, "PATCH", f"/admin/variants/{retired.variant_id}", json={"is_active": False})
    assert res.status_code == 204

    stack.call(customer, "GET", "/cart")
    res = stack.call(customer, "POST", "/checkout", json=order_body(5000))
    assert res.status_code == 201, res.text


def test_hidden_variant_cannot_be_put_in_a_cart_through_postgrest(stack, admin, customer):
    hidden = stack.item(admin)
    stack.call(admin, "PATCH", f"/admin/products/{hidden.product_id}", json={"is_active": False})

    res = stack.direct(customer, "POST", "cart_items", json={"user_id": customer.id, "variant_id": hidden.variant_id, "quantity": 1})
    assert res.status_code == 403, res.text


@pytest.mark.parametrize("path", ["/checkout", "/cart/merge"])
def test_oversized_anonymous_body_is_rejected_unread(stack, path):
    body = b'{"x":"' + b"a" * (8 * 1024 * 1024) + b'"}'
    res = stack.http.post(stack.api + path, content=body, headers={"Content-Type": "application/json"})
    assert res.status_code == 413


def test_oversized_chunked_body_is_rejected(stack):
    def chunks():
        yield b'{"x":"'
        for _ in range(128):
            yield b"a" * 65536
        yield b'"}'

    res = stack.http.post(stack.api + "/checkout", content=chunks(), headers={"Content-Type": "application/json"})
    assert res.status_code == 413


def test_websocket_closes_on_message_flood(stack):
    product_id = stack.service("GET", "products?select=id&is_active=eq.true&limit=1").json()[0]["id"]
    message = json.dumps({"type": "subscribe", "product_ids": [product_id]})
    with connect(stack.ws_url) as ws:
        with pytest.raises(ConnectionClosed) as closed:
            for _ in range(300):
                ws.send(message)
            while True:
                ws.recv(timeout=15)
    assert closed.value.rcvd is not None and closed.value.rcvd.code == 1008


@pytest.mark.parametrize(
    "path",
    ["/search/suggestions?q=ab%00", "/products?q=ab%00", "/products?category=a%00", "/products/ab%00"],
)
def test_nul_byte_from_anonymous_client_is_not_a_500(stack, path):
    res = stack.call(None, "GET", path)
    assert res.status_code < 500, res.text


def test_nul_byte_in_shipping_address_is_not_a_500(stack, admin, customer):
    stack.add(customer, stack.item(admin))
    body = order_body(5000)
    body["shipping_address"] = {**body["shipping_address"], "line1": "Calle \x00 Mayor"}
    res = stack.call(customer, "POST", "/checkout", json=body)
    assert res.status_code == 422, res.text


def test_absurd_review_offset_is_not_a_500(stack):
    res = stack.call(None, "GET", "/products/kova-k75/reviews?offset=999999999999999999999999")
    assert res.status_code == 422, res.text


def test_integer_overflow_in_cart_total_is_not_a_500(stack, admin, customer):
    stack.add(customer, stack.item(admin, price=100_000_000, stock=99), quantity=99)
    res = stack.call(customer, "POST", "/checkout/quote", json={"shipping_method": "pickup"})
    assert res.status_code == 422, res.text

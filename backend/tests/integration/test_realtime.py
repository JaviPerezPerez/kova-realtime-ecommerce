"""De un COMMIT en Postgres a un WebSocket, pasando por Supabase Realtime."""

import json
import time

import pytest
from websockets.sync.client import connect

from .conftest import order_body


def wait_for(ws, predicate, timeout: float = 10) -> dict:
    deadline = time.monotonic() + timeout
    while (left := deadline - time.monotonic()) > 0:
        message = json.loads(ws.recv(timeout=left))
        if predicate(message):
            return message
    raise TimeoutError


def of_type(kind: str):
    return lambda message: message["type"] == kind


def authenticate(ws, user) -> None:
    ws.send(json.dumps({"type": "auth", "token": user.token}))
    wait_for(ws, of_type("authenticated"))


def test_a_purchase_reaches_other_visitors(stack, admin, customer):
    item = stack.item(admin, stock=8)
    stack.add(customer, item, quantity=3)
    with connect(stack.ws_url) as visitor:
        visitor.send(json.dumps({"type": "subscribe", "product_ids": [item.product_id]}))
        wait_for(visitor, of_type("subscribed"))

        res = stack.call(customer, "POST", "/checkout", json=order_body(15000))
        assert res.status_code == 201, res.text

        event = wait_for(visitor, lambda m: m["type"] == "stock" and m["stock"] == 5)
        assert event["variant_id"] == item.variant_id


def test_order_status_reaches_its_owner_and_nobody_else(stack, admin, customer):
    stack.add(customer, stack.item(admin))
    res = stack.call(customer, "POST", "/checkout", json=order_body(5000))
    assert res.status_code == 201, res.text
    order_id = res.json()["id"]

    with connect(stack.ws_url) as owner, connect(stack.ws_url) as stranger:
        authenticate(owner, customer)
        authenticate(stranger, stack.user())

        res = stack.call(admin, "PATCH", f"/admin/orders/{order_id}/status", json={"status": "confirmed"})
        assert res.status_code == 200, res.text

        event = wait_for(owner, of_type("order_status"))
        assert event == {"type": "order_status", "order_id": order_id, "order_number": event["order_number"], "status": "confirmed"}
        with pytest.raises(TimeoutError):
            wait_for(stranger, of_type("order_status"), timeout=3)


def test_invalid_token_does_not_authenticate(stack):
    with connect(stack.ws_url) as ws:
        ws.send(json.dumps({"type": "auth", "token": "no-es-un-jwt"}))
        assert wait_for(ws, of_type("error"))["code"] == "unauthorized"

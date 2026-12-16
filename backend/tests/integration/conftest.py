"""Infraestructura de los tests de integración: API real contra un Supabase local.

    supabase status -o env > /ruta/a/supabase-test.env
    KOVA_TEST_ENV=/ruta/a/supabase-test.env pytest tests/integration

Sin KOVA_TEST_ENV se omiten. Escriben usuarios, productos y pedidos: se niegan a
arrancar contra nada que no sea localhost, y conviene darles una base de datos propia.
"""

import os
import secrets
import socket
import subprocess
import sys
import time
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import httpx
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = os.environ.get("KOVA_TEST_ENV")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    here = Path(__file__).parent
    for item in items:
        if here in item.path.parents:
            item.add_marker(pytest.mark.integration)
            if not ENV_FILE:
                item.add_marker(pytest.mark.skip(reason="define KOVA_TEST_ENV para los tests de integración"))


@dataclass(frozen=True)
class User:
    id: str
    email: str
    token: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


@dataclass(frozen=True)
class Item:
    product_id: str
    slug: str
    variant_id: str


ADDRESS = {
    "full_name": "Ana Prueba",
    "line1": "Calle Mayor 1",
    "city": "Madrid",
    "postal_code": "28013",
    "country": "ES",
}


def order_body(total: int, number: str = "4242424242424242", key: str | None = None) -> dict:
    return {
        "idempotency_key": key or str(uuid.uuid4()),
        "shipping_method": "pickup",
        "shipping_address": ADDRESS,
        "card": {"number": number, "exp_month": 12, "exp_year": 2099, "cvc": "123"},
        "expected_total_cents": total,
    }


class Stack:
    """Atajos sobre la API, PostgREST y Auth del entorno de test."""

    def __init__(self, env: dict[str, str], base: str, http: httpx.Client) -> None:
        self.env = env
        self.base = base
        self.api = f"{base}/api/v1"
        self.ws_url = base.replace("http://", "ws://") + "/api/v1/ws"
        self.rest = env["API_URL"] + "/rest/v1"
        self.http = http

    def user(self, name: str = "Cliente Test", *, admin: bool = False, metadata: dict | None = None) -> User:
        email = f"{uuid.uuid4().hex}@test.example"
        res = self.http.post(
            self.env["API_URL"] + "/auth/v1/signup",
            headers={"apikey": self.env["PUBLISHABLE_KEY"]},
            json={"email": email, "password": secrets.token_urlsafe(18), "data": {"full_name": name, **(metadata or {})}},
        )
        res.raise_for_status()
        user = User(res.json()["user"]["id"], email, res.json()["access_token"])
        if admin:
            self.service("PATCH", f"profiles?id=eq.{user.id}", json={"role": "admin"}).raise_for_status()
        return user

    def service(self, method: str, path: str, **kwargs) -> httpx.Response:
        return self.http.request(method, f"{self.rest}/{path}", headers={"apikey": self.env["SECRET_KEY"]}, **kwargs)

    def direct(self, user: User | None, method: str, path: str, **kwargs) -> httpx.Response:
        """PostgREST sin pasar por FastAPI: lo que puede hacer cualquiera con la clave pública."""
        headers = {"apikey": self.env["PUBLISHABLE_KEY"], **(user.headers if user else {})}
        return self.http.request(method, f"{self.rest}/{path}", headers=headers, **kwargs)

    def call(self, user: User | None, method: str, path: str, **kwargs) -> httpx.Response:
        return self.http.request(method, self.api + path, headers=user.headers if user else {}, **kwargs)

    def item(self, admin: User, *, price: int = 5000, stock: int = 10) -> Item:
        slug = f"test-{uuid.uuid4().hex}"
        category = self.call(None, "GET", "/categories").json()[0]["id"]
        res = self.call(admin, "POST", "/admin/products", json={"category_id": category, "slug": slug, "name": "Test", "brand": "Test"})
        assert res.status_code == 201, res.text
        product_id = res.json()["id"]
        res = self.call(admin, "POST", f"/admin/products/{product_id}/variants", json={"sku": slug, "name": "Única", "price_cents": price, "stock": stock})
        assert res.status_code == 201, res.text
        return Item(product_id, slug, res.json()["variants"][0]["id"])

    def add(self, user: User, item: Item, quantity: int = 1) -> None:
        res = self.call(user, "PUT", f"/cart/items/{item.variant_id}", json={"quantity": quantity})
        assert res.status_code == 200, res.text

    def stock(self, item: Item) -> int:
        return self.service("GET", f"product_variants?select=stock&id=eq.{item.variant_id}").json()[0]["stock"]


def _read_env(path: str) -> dict[str, str]:
    pairs = (line.strip().split("=", 1) for line in Path(path).read_text().splitlines() if "=" in line)
    return {k: v.strip('"') for k, v in pairs}


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def stack(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Stack]:
    assert ENV_FILE
    env = _read_env(ENV_FILE)
    host = urlparse(env["API_URL"]).hostname
    if host not in {"127.0.0.1", "localhost"}:
        pytest.exit(f"Los tests de integración escriben datos y solo corren contra localhost (API_URL apunta a {host})", 2)

    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    log_path = tmp_path_factory.mktemp("api") / "uvicorn.log"
    with log_path.open("w") as log, httpx.Client(timeout=30) as http:
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
            cwd=BACKEND_DIR,
            stdout=log,
            stderr=log,
            env={
                **os.environ,
                "ENVIRONMENT": "test",
                "SUPABASE_URL": env["API_URL"],
                "SUPABASE_PUBLISHABLE_KEY": env["PUBLISHABLE_KEY"],
                "SUPABASE_SECRET_KEY": env["SECRET_KEY"],
                "SUPABASE_REALTIME_KEY": env["SERVICE_ROLE_KEY"],
                "SUPABASE_JWT_ISSUER": "",
                "DEMO_SEED_ENABLED": "true",
            },
        )
        try:
            for _ in range(60):
                if server.poll() is not None:
                    pytest.fail(f"uvicorn no arrancó; log en {log_path}")
                try:
                    if http.get(base + "/health").json()["realtime"]:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(1)
            else:
                pytest.fail(f"la API o Realtime no estuvieron listos en 60 s; log en {log_path}")

            stack = Stack(env, base, http)
            res = http.post(stack.api + "/demo/seed")
            assert res.status_code == 200, res.text
            yield stack
        finally:
            server.terminate()
            server.wait(10)


@pytest.fixture(scope="session")
def admin(stack: Stack) -> User:
    return stack.user("Admin Test", admin=True)


@pytest.fixture
def customer(stack: Stack) -> User:
    return stack.user()

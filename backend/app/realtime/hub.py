"""Gestor de conexiones WebSocket: decide quién recibe cada evento."""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from fastapi import WebSocket


@dataclass(eq=False)
class Connection:
    websocket: WebSocket
    queue: asyncio.Queue[dict[str, Any] | None] = field(
        default_factory=lambda: asyncio.Queue(maxsize=256)
    )
    product_ids: set[str] = field(default_factory=set)
    user_id: str | None = None
    token_expires_at: int = 0

    def authenticate(self, user_id: UUID, expires_at: int) -> None:
        self.user_id = str(user_id)
        self.token_expires_at = expires_at

    def is_user(self, user_id: str) -> bool:
        # Un socket abierto no sobrevive a su token: al expirar deja de recibir eventos privados.
        return self.user_id == user_id and time.time() < self.token_expires_at

    def send(self, message: dict[str, Any]) -> None:
        try:
            self.queue.put_nowait(message)
        except asyncio.QueueFull:
            # Consumidor demasiado lento: se le desconecta en vez de frenar al resto.
            while not self.queue.empty():
                self.queue.get_nowait()
            self.queue.put_nowait(None)


class Hub:
    def __init__(self) -> None:
        self._connections: set[Connection] = set()

    def add(self, conn: Connection) -> None:
        self._connections.add(conn)

    def remove(self, conn: Connection) -> None:
        self._connections.discard(conn)

    def dispatch_change(self, table: str, record: dict[str, Any]) -> None:
        """Convierte una fila cambiada en Postgres en un evento mínimo para los clientes."""
        if table == "product_variants":
            product_id = record["product_id"]
            active = bool(record["is_active"])
            message = {
                "type": "stock",
                "product_id": product_id,
                "variant_id": record["id"],
                "stock": record["stock"] if active else 0,
                "is_active": active,
            }
            for conn in self._connections:
                if product_id in conn.product_ids:
                    conn.send(message)
        elif table == "orders":
            # Lista blanca de campos: la fila trae dirección y referencia de pago.
            message = {
                "type": "order_status",
                "order_id": record["id"],
                "order_number": record["order_number"],
                "status": record["status"],
            }
            for conn in self._connections:
                if conn.is_user(record["user_id"]):
                    conn.send(message)

    def broadcast_resync(self) -> None:
        """Puede haberse perdido algún evento: los clientes deben volver a pedir su estado."""
        for conn in self._connections:
            conn.send({"type": "resync"})

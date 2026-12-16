"""WebSocket de eventos en vivo.

Cliente -> servidor
    {"type": "subscribe", "product_ids": ["<uuid>", ...]}   reemplaza la suscripción
    {"type": "auth", "token": "<access_token>"}             activa eventos de tus pedidos
    {"type": "ping"}

Servidor -> cliente
    {"type": "stock", "product_id", "variant_id", "stock", "is_active"}
    {"type": "order_status", "order_id", "order_number", "status"}
    {"type": "resync"}                                       vuelve a pedir el estado por REST
    {"type": "subscribed" | "authenticated" | "pong"}
    {"type": "error", "code": "..."}

El token viaja en un mensaje y no en la query string, para que no acabe en logs.
"""

import asyncio
import contextlib
import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from app.core.errors import AppError
from app.core.limits import TokenBucket
from app.realtime.hub import Connection

router = APIRouter()


class _Subscribe(BaseModel):
    type: Literal["subscribe"]
    product_ids: list[UUID] = Field(max_length=100)


class _Auth(BaseModel):
    type: Literal["auth"]
    token: str = Field(max_length=8192)


class _Ping(BaseModel):
    type: Literal["ping"]


_message = TypeAdapter(Annotated[_Subscribe | _Auth | _Ping, Field(discriminator="type")])


async def _writer(conn: Connection) -> None:
    while (message := await conn.queue.get()) is not None:
        await conn.websocket.send_json(message)
    await conn.websocket.close(code=status.WS_1013_TRY_AGAIN_LATER)


async def _reader(conn: Connection) -> None:
    state = conn.websocket.app.state
    # Cada `subscribe` cuesta una consulta y cada `auth` una verificación de firma.
    budget = TokenBucket(capacity=20, rate=1)
    while True:
        frame = await conn.websocket.receive()
        if frame["type"] == "websocket.disconnect":
            return
        if not budget.take():
            await conn.websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        try:
            msg = _message.validate_python(json.loads(frame.get("text") or ""))
        except (ValueError, ValidationError):
            conn.send({"type": "error", "code": "invalid_message"})
            continue

        match msg:
            case _Ping():
                conn.send({"type": "pong"})
            case _Auth(token=token):
                try:
                    user = await state.verifier.verify(token)
                except AppError as exc:
                    conn.send({"type": "error", "code": exc.code})
                else:
                    conn.authenticate(user.id, user.expires_at)
                    conn.send({"type": "authenticated"})
            case _Subscribe(product_ids=ids):
                visible: set[str] = set()
                if ids:
                    # Consulta anónima: solo se puede escuchar lo que se puede ver.
                    try:
                        async with state.db.as_caller(None) as client:
                            res = await (
                                client.from_("products").select("id").in_("id", [str(i) for i in ids]).execute()
                            )
                    except Exception:
                        conn.send({"type": "error", "code": "service_unavailable"})
                        continue
                    visible = {row["id"] for row in res.data}
                conn.product_ids = visible
                conn.send({"type": "subscribed"})


@router.websocket("/ws")
async def events(websocket: WebSocket) -> None:
    origin = websocket.headers.get("origin")
    # Los navegadores no aplican CORS a WebSockets: el origen se comprueba a mano.
    if origin is not None and origin not in websocket.app.state.settings.cors_origin_list:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    hub = websocket.app.state.hub
    conn = Connection(websocket)
    hub.add(conn)
    tasks = [asyncio.create_task(_reader(conn)), asyncio.create_task(_writer(conn))]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        hub.remove(conn)
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, RuntimeError):
                await task

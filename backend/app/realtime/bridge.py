"""Puente Supabase Realtime -> Hub.

El backend mantiene una única suscripción a postgres_changes y reparte los
eventos por sus propios WebSockets. Como la fuente es el WAL de Postgres, da
igual quién cambie el dato: un checkout, el panel admin u otra réplica de la API.
"""

import asyncio
import contextlib
import logging
from typing import Any

from realtime import AsyncRealtimeClient, RealtimeSubscribeStates

from app.core.config import Settings
from app.realtime.hub import Hub

logger = logging.getLogger(__name__)

_JOIN_TIMEOUT = 15
_MAX_BACKOFF = 30


class RealtimeBridge:
    def __init__(self, settings: Settings, hub: Hub) -> None:
        self._url = f"{settings.base_url}/realtime/v1"
        self._key = settings.supabase_realtime_key.get_secret_value()
        self._hub = hub
        self._task: asyncio.Task | None = None
        self.connected = False

    def start(self) -> None:
        if not self._key:
            logger.warning("SUPABASE_REALTIME_KEY vacía: eventos en tiempo real desactivados")
            return
        self._task = asyncio.create_task(self._supervise(), name="realtime-bridge")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

    async def _supervise(self) -> None:
        # realtime-py solo se reconecta solo si el cierre es con error; ante un
        # cierre limpio se quedaría mudo. La reconexión se gestiona aquí.
        backoff = 1
        while True:
            try:
                await self._run_once()
                backoff = 1
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                # Sin traceback: la URL de conexión contiene la clave.
                logger.warning("Realtime no disponible (%s); reintento en %ss", type(exc).__name__, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, _MAX_BACKOFF)

    async def _run_once(self) -> None:
        client = AsyncRealtimeClient(self._url, token=self._key, auto_reconnect=False, max_retries=1)
        ready = asyncio.Event()

        def on_system(payload: Any) -> None:
            # "SUBSCRIBED" llega antes de que el listener del WAL esté montado;
            # este mensaje de sistema es el que confirma que ya hay eventos.
            if payload.extension == "postgres_changes" and payload.status == "ok":
                ready.set()

        def on_change(payload: dict[str, Any]) -> None:
            data = payload["data"]
            record = data.get("record")
            if record:
                self._hub.dispatch_change(data["table"], record)

        try:
            await client.connect()
            channel = client.channel("kova-backend")
            channel.on_system(on_system)
            for event, table in (("UPDATE", "product_variants"), ("INSERT", "product_variants"), ("UPDATE", "orders")):
                channel.on_postgres_changes(event, schema="public", table=table, callback=on_change)
            await channel.subscribe()
            await asyncio.wait_for(ready.wait(), _JOIN_TIMEOUT)

            logger.info("Realtime conectado")
            self.connected = True
            self._hub.broadcast_resync()

            while channel.is_joined:
                listener = client._listen_task
                if listener is None or listener.done():
                    break
                await asyncio.sleep(1)
            logger.warning("Se ha perdido la conexión con Realtime")
        finally:
            self.connected = False
            with contextlib.suppress(Exception):
                await client.close()

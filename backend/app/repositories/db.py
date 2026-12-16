"""Fábrica de clientes PostgREST.

IMPORTANTE: postgrest-py muta las cabeceras del `httpx.AsyncClient` que se le
inyecte. Compartir un cliente HTTP entre usuarios filtraría el JWT de uno en
las peticiones de otro, así que cada cliente de usuario es dueño del suyo.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from postgrest import AsyncPostgrestClient

from app.core.config import Settings


class Database:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        secret = settings.supabase_secret_key.get_secret_value()
        # service_role: salta RLS. Identidad fija, así que puede vivir toda la app.
        self.service = AsyncPostgrestClient(
            settings.rest_url,
            # Solo en `apikey`: no es un JWT, y como Bearer PostgREST la rechaza.
            headers={"apikey": secret},
        )

    @asynccontextmanager
    async def as_caller(self, token: str | None) -> AsyncIterator[AsyncPostgrestClient]:
        """Cliente sujeto a RLS: con el JWT del usuario, o anónimo si es None."""
        headers = {"apikey": self._settings.supabase_publishable_key}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        async with AsyncPostgrestClient(self._settings.rest_url, headers=headers) as client:
            yield client

    async def aclose(self) -> None:
        await self.service.aclose()

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from postgrest import AsyncPostgrestClient

from app.core.errors import Forbidden, Unauthorized
from app.core.security import AuthUser
from app.repositories.db import Database

_bearer = HTTPBearer(auto_error=False)


def get_db(request: Request) -> Database:
    return request.app.state.db


DB = Annotated[Database, Depends(get_db)]


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> AuthUser:
    if credentials is None:
        raise Unauthorized()
    return await request.app.state.verifier.verify(credentials.credentials)


CurrentUser = Annotated[AuthUser, Depends(get_current_user)]


async def get_admin_user(user: CurrentUser, db: DB) -> AuthUser:
    # El rol se consulta en la BD en cada petición. No se confía en ningún
    # claim: degradar a un admin surte efecto sin esperar a que expire su token.
    res = await db.service.from_("profiles").select("role").eq("id", str(user.id)).execute()
    if not res.data or res.data[0]["role"] != "admin":
        raise Forbidden()
    return user


AdminUser = Annotated[AuthUser, Depends(get_admin_user)]


async def get_public_client(db: DB) -> AsyncIterator[AsyncPostgrestClient]:
    async with db.as_caller(None) as client:
        yield client


async def get_user_client(user: CurrentUser, db: DB) -> AsyncIterator[AsyncPostgrestClient]:
    async with db.as_caller(user.token) as client:
        yield client


async def get_admin_client(user: AdminUser, db: DB) -> AsyncIterator[AsyncPostgrestClient]:
    # Incluso el admin opera con su propio JWT: la RLS actúa como segunda barrera.
    async with db.as_caller(user.token) as client:
        yield client


PublicClient = Annotated[AsyncPostgrestClient, Depends(get_public_client)]
UserClient = Annotated[AsyncPostgrestClient, Depends(get_user_client)]
AdminClient = Annotated[AsyncPostgrestClient, Depends(get_admin_client)]

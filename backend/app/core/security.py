"""Verificación local de los JWT de Supabase Auth contra su JWKS."""

import asyncio
import time
from dataclasses import dataclass
from uuid import UUID

import httpx
import jwt

from app.core.errors import ServiceUnavailable, Unauthorized

# Lista cerrada y solo asimétrica: descarta `none` y los ataques de confusión
# HS256-con-la-clave-pública. El algoritmo nunca se elige a partir del token.
ALLOWED_ALGORITHMS = ("ES256", "RS256")


@dataclass(frozen=True, slots=True)
class AuthUser:
    id: UUID
    token: str
    expires_at: int


class JWKSCache:
    def __init__(
        self,
        url: str,
        http: httpx.AsyncClient,
        *,
        ttl: float = 600,
        min_refetch_interval: float = 30,
    ) -> None:
        self._url = url
        self._http = http
        self._ttl = ttl
        self._min_refetch_interval = min_refetch_interval
        self._keys: dict[str, jwt.PyJWK] = {}
        self._fetched_at = float("-inf")
        self._attempted_at = float("-inf")
        self._lock = asyncio.Lock()

    async def get(self, kid: str) -> jwt.PyJWK:
        if kid in self._keys and time.monotonic() - self._fetched_at < self._ttl:
            return self._keys[kid]

        async with self._lock:
            now = time.monotonic()
            fresh = now - self._fetched_at < self._ttl
            if kid in self._keys and fresh:
                return self._keys[kid]
            # El cooldown evita que tokens con `kid` inventados nos conviertan
            # en un amplificador de peticiones contra el endpoint JWKS.
            if now - self._attempted_at >= self._min_refetch_interval:
                self._attempted_at = now
                await self._refresh()

        if kid not in self._keys or time.monotonic() - self._fetched_at >= self._ttl:
            if not self._keys:
                raise ServiceUnavailable()
            raise Unauthorized()
        return self._keys[kid]

    async def _refresh(self) -> None:
        try:
            res = await self._http.get(self._url)
            res.raise_for_status()
            keyset = res.json()["keys"]
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise ServiceUnavailable() from exc

        keys: dict[str, jwt.PyJWK] = {}
        for raw in keyset:
            if raw.get("kid") and raw.get("alg") in ALLOWED_ALGORITHMS:
                keys[raw["kid"]] = jwt.PyJWK(raw)
        self._keys = keys
        self._fetched_at = time.monotonic()


class TokenVerifier:
    def __init__(self, jwks: JWKSCache, *, issuer: str, audience: str) -> None:
        self._jwks = jwks
        self._issuer = issuer
        self._audience = audience

    async def verify(self, token: str) -> AuthUser:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise Unauthorized() from exc

        kid = header.get("kid")
        if not isinstance(kid, str) or header.get("alg") not in ALLOWED_ALGORITHMS:
            raise Unauthorized()

        key = await self._jwks.get(kid)
        try:
            claims = jwt.decode(
                token,
                key,
                algorithms=[key.algorithm_name],
                audience=self._audience,
                issuer=self._issuer,
                leeway=5,
                options={"require": ["exp", "sub", "aud", "iss"]},
            )
            user_id = UUID(claims["sub"])
        except (jwt.PyJWTError, ValueError) as exc:
            raise Unauthorized() from exc

        if claims.get("role") != "authenticated" or claims.get("is_anonymous"):
            raise Unauthorized()

        return AuthUser(id=user_id, token=token, expires_at=int(claims["exp"]))

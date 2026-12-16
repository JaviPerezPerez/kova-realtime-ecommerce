import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routers import admin, catalog, commerce, demo, realtime
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.limits import BodySizeLimitMiddleware
from app.core.security import JWKSCache, TokenVerifier
from app.realtime.bridge import RealtimeBridge
from app.realtime.hub import Hub
from app.repositories.db import Database

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s  %(message)s")
# Estas librerías registran URLs o tramas completas, que pueden contener claves.
for noisy in ("httpx", "realtime", "websockets"):
    logging.getLogger(noisy).setLevel(logging.CRITICAL)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=5) as http:
        app.state.settings = settings
        app.state.http = http
        app.state.db = Database(settings)
        app.state.verifier = TokenVerifier(
            JWKSCache(settings.jwks_url, http),
            issuer=settings.jwt_issuer,
            audience=settings.supabase_jwt_audience,
        )
        app.state.hub = Hub()
        app.state.bridge = RealtimeBridge(settings, app.state.hub)
        app.state.bridge.start()
        try:
            yield
        finally:
            await app.state.bridge.stop()
            await app.state.db.aclose()


async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    # El handler por defecto devuelve `input`, es decir, haría eco del número de tarjeta.
    details = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    return JSONResponse(
        {"error": {"code": "validation_error", "message": "Los datos no son válidos", "details": details}},
        status_code=422,
    )


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Kova Store API", version="1.0.0", lifespan=lifespan)
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
    )
    register_error_handlers(app)
    app.add_exception_handler(RequestValidationError, _validation_error)  # type: ignore[arg-type]

    api = APIRouter(prefix="/api/v1")
    for module in (catalog, commerce, admin, realtime, demo):
        api.include_router(module.router)
    app.include_router(api)

    @app.get("/health", tags=["salud"])
    async def health(request: Request) -> dict[str, object]:
        return {"status": "ok", "realtime": request.app.state.bridge.connected}

    return app


app = create_app()

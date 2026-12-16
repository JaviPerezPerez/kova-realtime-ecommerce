"""Errores de dominio y su traducción a HTTP.

Todas las respuestas de error tienen la misma forma:
    {"error": {"code": "...", "message": "...", "details": ...}}
"""

import json
import logging
from typing import Any

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from postgrest.exceptions import APIError

logger = logging.getLogger(__name__)


class AppError(Exception):
    status_code = 400
    code = "bad_request"
    message = "Petición no válida"

    def __init__(self, message: str | None = None, *, details: Any = None) -> None:
        self.message = message or self.message
        self.details = details
        super().__init__(self.message)


class Unauthorized(AppError):
    status_code, code, message = 401, "unauthorized", "Autenticación requerida"


class PaymentDeclined(AppError):
    status_code, code, message = 402, "payment_declined", "El pago ha sido rechazado"


class Forbidden(AppError):
    status_code, code, message = 403, "forbidden", "No tienes permiso para esta operación"


class NotFound(AppError):
    status_code, code, message = 404, "not_found", "Recurso no encontrado"


class Conflict(AppError):
    status_code, code, message = 409, "conflict", "La operación entra en conflicto con el estado actual"


class Unprocessable(AppError):
    status_code, code, message = 422, "unprocessable", "Los datos no son válidos"


class ServiceUnavailable(AppError):
    status_code, code, message = 503, "service_unavailable", "Servicio no disponible temporalmente"


# SQLSTATE -> (status, code, mensaje público). El mensaje de Postgres nunca sale al cliente.
_DB_ERRORS: dict[str, tuple[int, str, str]] = {
    "KV001": (409, "insufficient_stock", "No hay stock suficiente"),
    "KV002": (409, "total_changed", "El total del pedido ha cambiado; revísalo antes de pagar"),
    "KV003": (422, "empty_cart", "El carrito está vacío"),
    "KV004": (422, "invalid_shipping_method", "Método de envío no válido"),
    "KV005": (404, "not_found", "Recurso no encontrado"),
    "KV006": (409, "invalid_transition", "Ese cambio de estado no está permitido"),
    "KV007": (403, "forbidden", "No tienes permiso para esta operación"),
    "42501": (403, "forbidden", "No tienes permiso para esta operación"),
    "23505": (409, "already_exists", "Ya existe un registro con esos datos"),
    "23503": (409, "reference_conflict", "El registro está relacionado con otros datos"),
    "23514": (422, "constraint_violation", "Algún valor está fuera del rango permitido"),
    "22P02": (422, "invalid_value", "Algún valor tiene un formato no válido"),
    "22P05": (422, "invalid_value", "Algún valor tiene un formato no válido"),
    "22021": (422, "invalid_value", "Algún valor tiene un formato no válido"),
    "22003": (422, "constraint_violation", "Algún valor está fuera del rango permitido"),
    "PGRST116": (404, "not_found", "Recurso no encontrado"),
    "PGRST301": (401, "unauthorized", "Autenticación requerida"),
    "PGRST303": (401, "unauthorized", "Autenticación requerida"),
}


def _response(status: int, code: str, message: str, details: Any = None) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return JSONResponse(
        {"error": {"code": code, "message": message, "details": details}},
        status_code=status,
        headers=headers,
    )


async def _handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    return _response(exc.status_code, exc.code, exc.message, exc.details)


async def _handle_db_error(_: Request, exc: APIError) -> JSONResponse:
    mapped = _DB_ERRORS.get(exc.code or "")
    if mapped is None:
        logger.error("Error de PostgREST sin mapear: code=%s message=%s", exc.code, exc.message)
        return _response(500, "internal_error", "Error interno")

    details = None
    # Solo nuestros errores KV* llevan un DETAIL pensado para el cliente.
    if exc.code in {"KV001", "KV002"} and exc.details:
        try:
            details = json.loads(exc.details)
        except ValueError:
            details = None
    return _response(*mapped, details)


async def _handle_transport_error(_: Request, exc: httpx.TransportError) -> JSONResponse:
    logger.error("Supabase inaccesible: %r", exc)
    return _response(503, "service_unavailable", "Servicio no disponible temporalmente")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)  # type: ignore[arg-type]
    app.add_exception_handler(APIError, _handle_db_error)  # type: ignore[arg-type]
    app.add_exception_handler(httpx.TransportError, _handle_transport_error)  # type: ignore[arg-type]

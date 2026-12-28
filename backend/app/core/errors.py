"""Typed domain exceptions and FastAPI error handlers."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class JarvisError(Exception):
    status_code: int = 500
    code: str = "internal_error"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code


class PermissionDeniedError(JarvisError):
    status_code = 403
    code = "permission_denied"


class AuthenticationError(JarvisError):
    status_code = 401
    code = "authentication_failed"


class NotFoundError(JarvisError):
    status_code = 404
    code = "not_found"


class ValidationError(JarvisError):
    status_code = 400
    code = "validation_error"


class ExternalServiceError(JarvisError):
    status_code = 503
    code = "service_unavailable"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(JarvisError)
    async def jarvis_error_handler(_request: Request, exc: JarvisError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}},
        )

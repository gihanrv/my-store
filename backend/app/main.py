"""FastAPI application entrypoint (Lambda via Mangum)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import cast

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request
from starlette.responses import Response

from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import (
    AppError,
    app_error_handler,
    http_exception_handler,
    validation_exception_handler,
)
from app.core.middleware import OriginVerifyMiddleware, RequestContextMiddleware

ExceptionHandler = Callable[[Request, Exception], Response | Awaitable[Response]]


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Cerridwen Spiritual Healing Academy API",
        version="0.1.0",
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url=None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "X-Request-Id",
            "X-Origin-Verify",
        ],
    )
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(OriginVerifyMiddleware, settings=settings)

    app.add_exception_handler(AppError, cast(ExceptionHandler, app_error_handler))
    app.add_exception_handler(
        StarletteHTTPException, cast(ExceptionHandler, http_exception_handler)
    )
    app.add_exception_handler(
        RequestValidationError, cast(ExceptionHandler, validation_exception_handler)
    )

    app.include_router(api_router)
    return app


app = create_app()
handler = Mangum(app, lifespan="off")

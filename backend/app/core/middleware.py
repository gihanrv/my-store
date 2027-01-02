"""ASGI middleware for request IDs, security headers, and origin verification."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from app.core.config import Settings
from app.core.errors import problem_response


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        return response


class OriginVerifyMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        super().__init__(app)
        self.settings = settings

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if not self.settings.origin_verify_enforced:
            return await call_next(request)

        # Health checks from inside AWS may skip Cloudflare header.
        if request.url.path in {"/health", "/"}:
            return await call_next(request)

        expected = self.settings.origin_verify_secret
        provided = request.headers.get(self.settings.origin_verify_header, "")
        if not expected or provided != expected:
            return problem_response(
                status_code=403,
                title="Forbidden",
                detail="Origin verification failed",
                request=request,
            )
        return await call_next(request)

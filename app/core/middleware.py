import logging
import time
import uuid
from collections import defaultdict, deque
from threading import Lock

from fastapi.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("fundapp.api")


class SecurityAndObservabilityMiddleware:
    """Middleware ASGI puro: trazabilidad (X-Request-ID), latencia y cabeceras de seguridad (ISO/IEC 25010)."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        request_id = headers.get("X-Request-ID") or str(uuid.uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        path = scope.get("path", "")
        method = scope.get("method", "")
        start_time = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message.get("status", 500)
                elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
                resp_headers = MutableHeaders(scope=message)
                resp_headers["X-Request-ID"] = request_id
                resp_headers["X-Process-Time-Ms"] = str(elapsed_ms)
                resp_headers["X-Content-Type-Options"] = "nosniff"
                resp_headers["X-Frame-Options"] = "DENY"
                resp_headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
                resp_headers["Permissions-Policy"] = "geolocation=(self)"
                if path.startswith("/api/v1/auth"):
                    resp_headers["Cache-Control"] = "no-store"

                logger.info(
                    "%s %s -> %s (%.2f ms) [req=%s]",
                    method,
                    path,
                    status_code,
                    elapsed_ms,
                    request_id,
                )
            await send(message)

        await self.app(scope, receive, send_wrapper)


class AuthRateLimitMiddleware:
    """Middleware ASGI puro: limita intentos excesivos en login y registro (ISO/IEC 25010 Seguridad)."""

    def __init__(self, app: ASGIApp, max_requests: int = 30, window_seconds: int = 60):
        self.app = app
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope.get("method") == "POST":
            path = scope.get("path", "")
            if path in {"/api/v1/auth/login", "/api/v1/auth/register"}:
                client = scope.get("client")
                client_ip = client[0] if client else "unknown"
                now = time.monotonic()

                with self._lock:
                    bucket = self._hits[client_ip]
                    cutoff = now - self._window_seconds
                    while bucket and bucket[0] < cutoff:
                        bucket.popleft()
                    if len(bucket) >= self._max_requests:
                        response = JSONResponse(
                            status_code=429,
                            content={
                                "detail": "Demasiadas solicitudes de autenticación. Intenta de nuevo en un minuto.",
                                "error_code": "RATE_LIMIT_EXCEEDED",
                            },
                        )
                        await response(scope, receive, send)
                        return
                    bucket.append(now)

        await self.app(scope, receive, send)

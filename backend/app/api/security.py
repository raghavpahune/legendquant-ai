"""Fail-closed authentication, rate limiting, and HTTP security headers."""

from collections import deque
import hmac
from threading import Lock
import time

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


def verify_bearer_token(auth_header: str | None, expected_token: str) -> tuple[bool, int, str]:
    """Verify Authorization: Bearer <token> in constant time; fail closed when unset."""
    clean_expected = expected_token.strip()
    if not clean_expected:
        return False, 503, "API authentication is not configured; access denied."
    if not auth_header:
        return False, 401, "Missing Authorization header."
    scheme, _, token = auth_header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return False, 401, "Authorization header must use Bearer token."
    if not hmac.compare_digest(token.strip(), clean_expected):
        return False, 401, "Invalid API token."
    return True, 200, "ok"


class SlidingWindowRateLimiter:
    """In-process per-client sliding-window rate limiter."""

    def __init__(self, max_requests_per_minute: int) -> None:
        if max_requests_per_minute < 1:
            raise ValueError("max_requests_per_minute must be >= 1")
        self.max_requests = max_requests_per_minute
        self.window_seconds = 60.0
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def allow(self, client_key: str, *, now: float | None = None) -> tuple[bool, int]:
        ts = time.monotonic() if now is None else now
        cutoff = ts - self.window_seconds
        with self._lock:
            bucket = self._hits.setdefault(client_key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(bucket[0] + self.window_seconds - ts) + 1)
                return False, retry_after
            bucket.append(ts)
            return True, 0


class SecurityAndRateLimitMiddleware(BaseHTTPMiddleware):
    """Apply sliding-window rate limiting and defensive security headers to every response."""

    def __init__(self, app, *, limiter: SlidingWindowRateLimiter) -> None:
        super().__init__(app)
        self.limiter = limiter

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method != "OPTIONS":
            client_ip = request.client.host if request.client else "unknown"
            allowed, retry_after = self.limiter.allow(client_ip)
            if not allowed:
                resp = JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Try again shortly."},
                    headers={"Retry-After": str(retry_after)},
                )
                _apply_security_headers(resp)
                return resp

        response = await call_next(request)
        _apply_security_headers(response)
        return response


def _apply_security_headers(response: Response) -> None:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"

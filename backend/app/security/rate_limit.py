from __future__ import annotations

import math
import os
import re
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response


MAX_TRACKED_CLIENTS = 1024
MAX_CONFIGURED_REQUESTS = 1_000
MAX_CONFIGURED_WINDOW_SECONDS = 86_400
MAX_CLIENT_KEY_LENGTH = 128
_LESSON_PATH = re.compile(r"^/api/session/[^/]+/nodes/[^/]+/lesson$")


@dataclass(frozen=True)
class RateLimitConfig:
    requests: int
    window_seconds: int

    @classmethod
    def from_environment(cls) -> RateLimitConfig:
        requests = _read_positive_integer("LLM_RATE_LIMIT_REQUESTS", "15")
        window_seconds = _read_positive_integer("LLM_RATE_LIMIT_WINDOW_SECONDS", "60")
        if requests > MAX_CONFIGURED_REQUESTS:
            raise ValueError(
                f"LLM_RATE_LIMIT_REQUESTS must not exceed {MAX_CONFIGURED_REQUESTS}"
            )
        if window_seconds > MAX_CONFIGURED_WINDOW_SECONDS:
            raise ValueError(
                "LLM_RATE_LIMIT_WINDOW_SECONDS must not exceed "
                f"{MAX_CONFIGURED_WINDOW_SECONDS}"
            )
        return cls(requests=requests, window_seconds=window_seconds)


def _read_positive_integer(name: str, default: str) -> int:
    raw_value = os.getenv(name, default)
    try:
        value = int(raw_value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a positive integer") from exc
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


class SlidingWindowRateLimiter:
    """Thread-safe, process-local sliding-window admission control."""

    def __init__(self, config: RateLimitConfig) -> None:
        self.config = config
        self._requests_by_client: dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def admit(self, client_host: str | None) -> tuple[bool, int]:
        host_key = (client_host or "unknown")[:MAX_CLIENT_KEY_LENGTH]

        with self._lock:
            now = time.monotonic()
            cutoff = now - self.config.window_seconds
            # Remove only expired clients; active clients are never evicted to make room.
            for tracked_host, timestamps in tuple(self._requests_by_client.items()):
                while timestamps and timestamps[0] <= cutoff:
                    timestamps.popleft()
                if not timestamps:
                    del self._requests_by_client[tracked_host]

            timestamps = self._requests_by_client.get(host_key)
            if timestamps is None:
                if len(self._requests_by_client) >= MAX_TRACKED_CLIENTS:
                    return False, self.config.window_seconds
                timestamps = deque()
                self._requests_by_client[host_key] = timestamps

            if len(timestamps) >= self.config.requests:
                retry_after = max(
                    1,
                    math.ceil(
                        timestamps[0] + self.config.window_seconds - now
                    ),
                )
                return False, retry_after

            timestamps.append(now)
            return True, 0


class LLMRateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, limiter: SlidingWindowRateLimiter) -> None:
        super().__init__(app)
        self.limiter = limiter

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if not _is_limited_endpoint(request.method, request.url.path):
            return await call_next(request)

        client_host = request.client.host if request.client is not None else None
        admitted, retry_after = self.limiter.admit(client_host)
        if not admitted:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(retry_after)},
                content={
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": "Too many requests. Please try again later.",
                    }
                },
            )
        return await call_next(request)


def _is_limited_endpoint(method: str, path: str) -> bool:
    normalized_path = path.rstrip("/") or "/"

    if method == "POST" and normalized_path in {
        "/api/discover",
        "/api/diagnose",
        "/api/contract",
    }:
        return True

    return (
        method == "GET"
        and _LESSON_PATH.fullmatch(normalized_path) is not None
    )

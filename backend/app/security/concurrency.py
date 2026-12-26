from __future__ import annotations

import os
import threading

DEFAULT_LLM_MAX_CONCURRENT_REQUESTS = 3


def deployment_security_enabled() -> bool:
    raw_value = os.getenv("DEPLOYMENT_SECURITY_ENABLED", "false").strip().lower()
    if raw_value not in {"true", "false"}:
        raise ValueError("DEPLOYMENT_SECURITY_ENABLED must be 'true' or 'false'")
    return raw_value == "true"


def max_concurrent_requests_from_environment() -> int:
    name = "LLM_MAX_CONCURRENT_REQUESTS"
    raw_value = os.getenv(name, str(DEFAULT_LLM_MAX_CONCURRENT_REQUESTS))
    try:
        value = int(raw_value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a positive integer") from exc
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


class ProcessWideConcurrencyGuard:
    """Non-blocking, thread-safe concurrency counter shared by the process."""

    def __init__(self) -> None:
        self._active = 0
        self._lock = threading.Lock()

    def try_acquire(self, maximum: int) -> bool:
        with self._lock:
            if self._active >= maximum:
                return False
            self._active += 1
            return True

    def release(self) -> None:
        with self._lock:
            if self._active <= 0:
                raise RuntimeError("Cannot release an unacquired LLM concurrency slot")
            self._active -= 1


LLM_CONCURRENCY_GUARD = ProcessWideConcurrencyGuard()

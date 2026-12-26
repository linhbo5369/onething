from __future__ import annotations

import os
import threading
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_LLM_GLOBAL_REQUEST_BUDGET = 200


def global_request_budget_from_environment() -> int:
    env_path = Path(__file__).resolve().parents[2] / ".env"
    load_dotenv(dotenv_path=env_path, override=False)

    name = "LLM_GLOBAL_REQUEST_BUDGET"
    raw_value = os.getenv(name, str(DEFAULT_LLM_GLOBAL_REQUEST_BUDGET))
    try:
        value = int(raw_value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a positive integer") from exc
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


class ProcessWideRequestBudget:
    """Thread-safe process-local counter for provider attempts."""

    def __init__(self) -> None:
        self._consumed = 0
        self._lock = threading.Lock()

    def try_consume(self, maximum: int) -> bool:
        with self._lock:
            if self._consumed >= maximum:
                return False
            self._consumed += 1
            return True


LLM_GLOBAL_REQUEST_BUDGET = ProcessWideRequestBudget()

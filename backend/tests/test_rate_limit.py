from __future__ import annotations

import importlib.util
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.security import rate_limit
from app.security.rate_limit import (
    LLMRateLimitMiddleware,
    RateLimitConfig,
    SlidingWindowRateLimiter,
)


LIMITED_PATHS = (
    ("POST", "/api/discover"),
    ("POST", "/api/diagnose"),
    ("POST", "/api/contract"),
    ("GET", "/api/session/session-1/nodes/node-1/lesson"),
)


def make_test_app(limiter: SlidingWindowRateLimiter) -> FastAPI:
    app = FastAPI()
    app.add_middleware(LLMRateLimitMiddleware, limiter=limiter)

    @app.post("/api/discover")
    async def discover():
        return {"endpoint": "discover"}

    @app.post("/api/diagnose")
    async def diagnose():
        return {"endpoint": "diagnose"}

    @app.post("/api/contract")
    async def contract():
        return {"endpoint": "contract"}

    @app.get("/api/session/{session_id}/nodes/{node_id}/lesson")
    async def lesson(session_id: str, node_id: str):
        return {"session_id": session_id, "node_id": node_id}

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/api/status")
    async def status():
        return {"status": "ok"}

    return app


def request(client: TestClient, method: str, path: str, **kwargs):
    return client.request(method, path, **kwargs)


def test_requests_within_limit_pass_and_excess_returns_retry_after():
    app = make_test_app(SlidingWindowRateLimiter(RateLimitConfig(2, 30)))
    with TestClient(app) as client:
        first = request(client, "POST", "/api/discover")
        second = request(client, "POST", "/api/diagnose")
        exceeded = request(client, "POST", "/api/contract")

    assert first.status_code == 200
    assert second.status_code == 200
    assert exceeded.status_code == 429
    assert exceeded.headers["retry-after"] == "30"
    assert exceeded.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"


def test_all_four_protected_endpoints_share_one_client_limit():
    app = make_test_app(SlidingWindowRateLimiter(RateLimitConfig(3, 45)))
    with TestClient(app) as client:
        responses = [request(client, method, path) for method, path in LIMITED_PATHS]

    assert [response.status_code for response in responses] == [200, 200, 200, 429]
    assert responses[-1].headers["retry-after"] == "45"


def test_sliding_window_expires_requests_using_mocked_monotonic_clock(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(
        rate_limit, "time", SimpleNamespace(monotonic=lambda: clock[0])
    )
    limiter = SlidingWindowRateLimiter(RateLimitConfig(2, 10))

    assert limiter.admit("client-a") == (True, 0)
    clock[0] = 104.0
    assert limiter.admit("client-a") == (True, 0)
    assert limiter.admit("client-a") == (False, 6)

    clock[0] = 110.0
    assert limiter.admit("client-a") == (True, 0)


def test_clients_have_independent_limits():
    limiter = SlidingWindowRateLimiter(RateLimitConfig(1, 20))

    assert limiter.admit("client-a") == (True, 0)
    assert limiter.admit("client-a") == (False, 20)
    assert limiter.admit("client-b") == (True, 0)


def test_concurrent_admission_never_exceeds_the_limit():
    limit = 7
    contender_count = 40
    limiter = SlidingWindowRateLimiter(RateLimitConfig(limit, 60))
    barrier = threading.Barrier(contender_count)

    def attempt(_: int) -> bool:
        barrier.wait()
        return limiter.admit("same-client")[0]

    with ThreadPoolExecutor(max_workers=contender_count) as executor:
        admitted = list(executor.map(attempt, range(contender_count)))

    assert sum(admitted) == limit


def test_tracking_capacity_rejects_new_clients_without_evicting_active_ones(
    monkeypatch,
):
    monkeypatch.setattr(rate_limit, "MAX_TRACKED_CLIENTS", 2)
    limiter = SlidingWindowRateLimiter(RateLimitConfig(1, 60))

    assert limiter.admit("active-a") == (True, 0)
    assert limiter.admit("active-b") == (True, 0)
    assert limiter.admit("new-client") == (False, 60)
    assert limiter.admit("active-a") == (False, 60)
    assert limiter.admit("active-b") == (False, 60)
    assert len(limiter._requests_by_client) == 2


def test_spoofed_forwarded_for_does_not_bypass_client_limit():
    app = make_test_app(SlidingWindowRateLimiter(RateLimitConfig(1, 60)))
    with TestClient(app) as client:
        first = client.post(
            "/api/discover", headers={"X-Forwarded-For": "198.51.100.1"}
        )
        second = client.post(
            "/api/discover", headers={"X-Forwarded-For": "203.0.113.9"}
        )

    assert first.status_code == 200
    assert second.status_code == 429


def test_non_llm_endpoints_remain_available_after_limit_is_exceeded():
    app = make_test_app(SlidingWindowRateLimiter(RateLimitConfig(1, 60)))
    with TestClient(app) as client:
        assert client.post("/api/discover").status_code == 200
        assert client.post("/api/diagnose").status_code == 429
        assert client.get("/health").status_code == 200
        assert client.get("/api/status").status_code == 200


def load_main_module(monkeypatch, *, security_enabled: str, requests: str):
    monkeypatch.setenv("DEPLOYMENT_SECURITY_ENABLED", security_enabled)
    monkeypatch.setenv("LLM_RATE_LIMIT_REQUESTS", requests)
    main_path = Path(__file__).parents[1] / "app" / "main.py"
    spec = importlib.util.spec_from_file_location("rate_limit_main_under_test", main_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_disabled_security_does_not_install_rate_limit_middleware(monkeypatch):
    module = load_main_module(monkeypatch, security_enabled="false", requests="not-an-int")

    assert all(
        middleware.cls is not LLMRateLimitMiddleware
        for middleware in module.app.user_middleware
    )


def test_enabled_security_rejects_invalid_rate_limit_configuration(monkeypatch):
    with pytest.raises(ValueError, match="LLM_RATE_LIMIT_REQUESTS must be a positive integer"):
        load_main_module(monkeypatch, security_enabled="true", requests="0")

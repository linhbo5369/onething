import asyncio
import importlib.util
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from threading import Barrier
from pathlib import Path

import httpx
import pytest
from openai import APITimeoutError
from pydantic import BaseModel

from app.llm import client as llm_client
from app.llm.client import LLMError, generate_structured
from app.security import concurrency


class Result(BaseModel):
    answer: str


class FakeCompletion:
    def __init__(self, content: str) -> None:
        self.choices = [
            type(
                "Choice",
                (),
                {
                    "message": type("Message", (), {"content": content})(),
                    "finish_reason": "stop",
                },
            )()
        ]


class FakeCompletions:
    def __init__(self, create):
        self._create = create
        self.calls = 0

    async def create(self, **kwargs: Any):
        self.calls += 1
        return await self._create(**kwargs)


class FakeClient:
    def __init__(self, create, close=None) -> None:
        self.chat = type(
            "Chat", (), {"completions": FakeCompletions(create)}
        )()
        self._close = close
        self.close_calls = 0

    async def close(self) -> None:
        self.close_calls += 1
        if self._close is not None:
            await self._close()


def configure(monkeypatch: pytest.MonkeyPatch, fake: FakeClient) -> None:
    monkeypatch.setenv("DEPLOYMENT_SECURITY_ENABLED", "true")
    monkeypatch.setenv("LLM_MAX_CONCURRENT_REQUESTS", "1")
    monkeypatch.setenv("LLM_API_KEY", "test-secret")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setattr(llm_client, "load_dotenv", lambda **kwargs: None)
    monkeypatch.setattr(llm_client, "AsyncOpenAI", lambda **kwargs: fake)


def install_isolated_guard(monkeypatch: pytest.MonkeyPatch):
    guard = concurrency.ProcessWideConcurrencyGuard()
    monkeypatch.setattr(concurrency, "LLM_CONCURRENCY_GUARD", guard)
    return guard


def assert_slot_is_free(guard: concurrency.ProcessWideConcurrencyGuard) -> None:
    assert guard.try_acquire(1)
    guard.release()


def test_concurrent_acquisition_never_exceeds_limit():
    maximum = 4
    attempts = 32
    guard = concurrency.ProcessWideConcurrencyGuard()
    barrier = Barrier(attempts)

    def acquire() -> bool:
        barrier.wait()
        return guard.try_acquire(maximum)

    with ThreadPoolExecutor(max_workers=attempts) as executor:
        results = list(executor.map(lambda _: acquire(), range(attempts)))

    acquired = sum(results)
    assert acquired == maximum
    assert acquired <= maximum
    for _ in range(acquired):
        guard.release()


def test_generate_structured_rejects_excess_before_provider_call(monkeypatch):
    guard = install_isolated_guard(monkeypatch)
    fake = FakeClient(lambda **kwargs: asyncio.sleep(0, result=FakeCompletion('{"answer":"ok"}')))
    configure(monkeypatch, fake)
    assert guard.try_acquire(1)

    async def invoke():
        with pytest.raises(LLMError) as exc:
            await generate_structured(
                system_prompt="", user_prompt="", response_model=Result
            )
        assert exc.value.code == "concurrency_limit_exceeded"

    try:
        asyncio.run(invoke())
        assert fake.chat.completions.calls == 0
    finally:
        guard.release()


def test_slot_remains_occupied_during_retry_and_cleanup(monkeypatch):
    guard = install_isolated_guard(monkeypatch)
    first_attempt = asyncio.Event()
    retry_sleep_entered = asyncio.Event()
    continue_retry = asyncio.Event()
    cleanup_entered = asyncio.Event()
    continue_cleanup = asyncio.Event()
    calls = 0

    async def create(**kwargs: Any):
        nonlocal calls
        calls += 1
        if calls == 1:
            first_attempt.set()
            request = httpx.Request("POST", "https://example.invalid")
            raise APITimeoutError(request=request)
        return FakeCompletion('{"answer":"retried"}')

    async def close() -> None:
        cleanup_entered.set()
        await continue_cleanup.wait()

    fake = FakeClient(create, close)
    configure(monkeypatch, fake)

    async def controlled_retry_sleep(delay: float) -> None:
        retry_sleep_entered.set()
        await continue_retry.wait()

    monkeypatch.setattr(llm_client.asyncio, "sleep", controlled_retry_sleep)

    async def assert_rejected_without_provider_call() -> None:
        calls_before = calls
        with pytest.raises(LLMError) as exc:
            await generate_structured(
                system_prompt="", user_prompt="competing", response_model=Result
            )
        assert exc.value.code == "concurrency_limit_exceeded"
        assert calls == calls_before

    async def exercise() -> None:
        operation = asyncio.create_task(
            generate_structured(
                system_prompt="", user_prompt="retry", response_model=Result
            )
        )
        await first_attempt.wait()
        await retry_sleep_entered.wait()
        await assert_rejected_without_provider_call()

        continue_retry.set()
        await cleanup_entered.wait()
        await assert_rejected_without_provider_call()
        continue_cleanup.set()

        assert await operation == Result(answer="retried")
        assert calls == 2
        assert fake.close_calls == 1

    asyncio.run(exercise())
    assert_slot_is_free(guard)


def test_slot_is_released_after_success_exception_and_cancellation(monkeypatch):
    guard = install_isolated_guard(monkeypatch)

    async def successful_create(**kwargs: Any):
        return FakeCompletion('{"answer":"ok"}')

    success_fake = FakeClient(successful_create)
    configure(monkeypatch, success_fake)
    assert asyncio.run(
        generate_structured(system_prompt="", user_prompt="", response_model=Result)
    ) == Result(answer="ok")
    assert_slot_is_free(guard)

    async def failing_create(**kwargs: Any):
        raise RuntimeError("provider failure")

    failure_fake = FakeClient(failing_create)
    configure(monkeypatch, failure_fake)
    with pytest.raises(LLMError) as exc:
        asyncio.run(
            generate_structured(
                system_prompt="", user_prompt="", response_model=Result
            )
        )
    assert exc.value.code == "provider_error"
    assert_slot_is_free(guard)

    entered_provider = asyncio.Event()
    never_continue = asyncio.Event()

    async def cancellable_create(**kwargs: Any):
        entered_provider.set()
        await never_continue.wait()
        return FakeCompletion('{"answer":"unused"}')

    cancellation_fake = FakeClient(cancellable_create)
    configure(monkeypatch, cancellation_fake)

    async def cancel_operation() -> None:
        operation = asyncio.create_task(
            generate_structured(
                system_prompt="", user_prompt="", response_model=Result
            )
        )
        await entered_provider.wait()
        operation.cancel()
        with pytest.raises(asyncio.CancelledError):
            await operation

    asyncio.run(cancel_operation())
    assert cancellation_fake.close_calls == 1
    assert_slot_is_free(guard)


def test_disabled_security_preserves_unlimited_existing_behavior(monkeypatch):
    guard = install_isolated_guard(monkeypatch)
    monkeypatch.setenv("DEPLOYMENT_SECURITY_ENABLED", "false")
    monkeypatch.setenv("LLM_MAX_CONCURRENT_REQUESTS", "not-a-number")
    fake = FakeClient(
        lambda **kwargs: asyncio.sleep(0, result=FakeCompletion('{"answer":"ok"}'))
    )
    configure(monkeypatch, fake)
    monkeypatch.setenv("DEPLOYMENT_SECURITY_ENABLED", "false")
    monkeypatch.setenv("LLM_MAX_CONCURRENT_REQUESTS", "not-a-number")

    assert asyncio.run(
        generate_structured(system_prompt="", user_prompt="", response_model=Result)
    ) == Result(answer="ok")
    assert fake.chat.completions.calls == 1
    assert_slot_is_free(guard)


def test_invalid_enabled_concurrency_configuration_fails_at_startup(monkeypatch):
    monkeypatch.setenv("DEPLOYMENT_SECURITY_ENABLED", "true")
    monkeypatch.setenv("LLM_MAX_CONCURRENT_REQUESTS", "0")

    main_path = Path(__file__).parents[1] / "app" / "main.py"

    spec = importlib.util.spec_from_file_location(
        "concurrency_main_under_test", main_path
    )

    assert spec is not None and spec.loader is not None

    module = importlib.util.module_from_spec(spec)

    with pytest.raises(
        ValueError,
        match="LLM_MAX_CONCURRENT_REQUESTS must be a positive integer",
    ):
        spec.loader.exec_module(module)

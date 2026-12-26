import asyncio
import importlib.util
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from typing import Any

import httpx
import pytest
from openai import APITimeoutError
from pydantic import BaseModel

from app.llm import client as llm_client
from app.llm.client import LLMError, generate_structured
from app.security import budget, concurrency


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
    def __init__(self, create) -> None:
        self._create = create
        self.calls = 0

    async def create(self, **kwargs: Any):
        self.calls += 1
        return await self._create(**kwargs)


class FakeClient:
    def __init__(self, create) -> None:
        self.chat = type(
            "Chat", (), {"completions": FakeCompletions(create)}
        )()
        self.close_calls = 0

    async def close(self) -> None:
        self.close_calls += 1


def install_isolated_state(monkeypatch: pytest.MonkeyPatch):
    request_budget = budget.ProcessWideRequestBudget()
    guard = concurrency.ProcessWideConcurrencyGuard()
    monkeypatch.setattr(budget, "LLM_GLOBAL_REQUEST_BUDGET", request_budget)
    monkeypatch.setattr(concurrency, "LLM_CONCURRENCY_GUARD", guard)
    monkeypatch.setattr(budget, "load_dotenv", lambda **kwargs: None)
    monkeypatch.setattr(llm_client, "load_dotenv", lambda **kwargs: None)
    monkeypatch.setenv("DEPLOYMENT_SECURITY_ENABLED", "true")
    monkeypatch.setenv("LLM_GLOBAL_REQUEST_BUDGET", "10")
    monkeypatch.setenv("LLM_MAX_CONCURRENT_REQUESTS", "2")
    monkeypatch.setenv("LLM_RATE_LIMIT_REQUESTS", "15")
    monkeypatch.setenv("LLM_RATE_LIMIT_WINDOW_SECONDS", "60")
    monkeypatch.setenv("LLM_API_KEY", "test-secret")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.invalid/v1")
    return request_budget, guard


def configure(fake: FakeClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(llm_client, "AsyncOpenAI", lambda **kwargs: fake)


def invoke():
    return asyncio.run(
        generate_structured(
            system_prompt="", user_prompt="", response_model=Result
        )
    )


def test_process_wide_budget_consumption_is_atomic_under_threads():
    maximum = 7
    attempts = 40
    request_budget = budget.ProcessWideRequestBudget()
    barrier = Barrier(attempts)

    def consume() -> bool:
        barrier.wait()
        return request_budget.try_consume(maximum)

    with ThreadPoolExecutor(max_workers=attempts) as executor:
        results = list(executor.map(lambda _: consume(), range(attempts)))

    assert sum(results) == maximum
    assert request_budget._consumed == maximum
    assert not request_budget.try_consume(maximum)


@pytest.mark.parametrize("provider_fails", [False, True], ids=["success", "failure"])
def test_successful_and_failed_provider_attempts_consume_budget(
    monkeypatch, provider_fails
):
    request_budget, _ = install_isolated_state(monkeypatch)

    async def create(**kwargs: Any):
        if provider_fails:
            raise RuntimeError("provider failure")
        return FakeCompletion('{"answer":"ok"}')

    fake = FakeClient(create)
    configure(fake, monkeypatch)

    if provider_fails:
        with pytest.raises(LLMError) as exc:
            invoke()
        assert exc.value.code == "provider_error"
    else:
        assert invoke() == Result(answer="ok")

    assert fake.chat.completions.calls == 1
    assert request_budget._consumed == 1


def test_retry_consumes_another_budget_unit(monkeypatch):
    request_budget, _ = install_isolated_state(monkeypatch)
    monkeypatch.setenv("LLM_GLOBAL_REQUEST_BUDGET", "2")
    outcomes = [
        APITimeoutError(request=httpx.Request("POST", "https://example.invalid")),
        FakeCompletion('{"answer":"retried"}'),
    ]

    async def create(**kwargs: Any):
        outcome = outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    fake = FakeClient(create)
    configure(fake, monkeypatch)
    monkeypatch.setattr(llm_client.asyncio, "sleep", lambda delay: _no_sleep())

    assert invoke() == Result(answer="retried")
    assert fake.chat.completions.calls == 2
    assert request_budget._consumed == 2


async def _no_sleep() -> None:
    return None


def test_exhaustion_blocks_provider_call_and_further_retry(monkeypatch):
    request_budget, _ = install_isolated_state(monkeypatch)
    monkeypatch.setenv("LLM_GLOBAL_REQUEST_BUDGET", "1")
    timeout = APITimeoutError(request=httpx.Request("POST", "https://example.invalid"))
    fake = FakeClient(lambda **kwargs: _raise(timeout))
    configure(fake, monkeypatch)
    monkeypatch.setattr(llm_client.asyncio, "sleep", lambda delay: _no_sleep())

    with pytest.raises(LLMError) as exc:
        invoke()
    assert exc.value.code == "budget_exhausted"
    assert fake.chat.completions.calls == 1
    assert request_budget._consumed == 1

    with pytest.raises(LLMError) as exc:
        invoke()
    assert exc.value.code == "budget_exhausted"
    assert fake.chat.completions.calls == 1
    assert request_budget._consumed == 1


async def _raise(error: BaseException):
    raise error


def test_concurrency_slot_is_released_after_budget_exhaustion(monkeypatch):
    request_budget, guard = install_isolated_state(monkeypatch)
    monkeypatch.setenv("LLM_GLOBAL_REQUEST_BUDGET", "1")
    assert request_budget.try_consume(1)
    fake = FakeClient(lambda **kwargs: _unexpected_provider_call())
    configure(fake, monkeypatch)

    with pytest.raises(LLMError) as exc:
        invoke()

    assert exc.value.code == "budget_exhausted"
    assert fake.chat.completions.calls == 0
    assert guard.try_acquire(1)
    guard.release()


async def _unexpected_provider_call():
    raise AssertionError("provider must not be called after budget exhaustion")


def test_disabled_security_does_not_consume_budget(monkeypatch):
    request_budget, _ = install_isolated_state(monkeypatch)
    monkeypatch.setenv("LLM_GLOBAL_REQUEST_BUDGET", "1")
    monkeypatch.setenv("DEPLOYMENT_SECURITY_ENABLED", "false")
    fake = FakeClient(
        lambda **kwargs: _return_completion('{"answer":"ok"}')
    )
    configure(fake, monkeypatch)
    monkeypatch.setenv("DEPLOYMENT_SECURITY_ENABLED", "false")

    assert invoke() == Result(answer="ok")
    assert request_budget._consumed == 0

    monkeypatch.setenv("DEPLOYMENT_SECURITY_ENABLED", "true")
    assert invoke() == Result(answer="ok")
    assert request_budget._consumed == 1
    with pytest.raises(LLMError) as exc:
        invoke()
    assert exc.value.code == "budget_exhausted"
    assert fake.chat.completions.calls == 2


async def _return_completion(content: str) -> FakeCompletion:
    return FakeCompletion(content)


def load_main_module(monkeypatch: pytest.MonkeyPatch):
    main_path = Path(__file__).parents[1] / "app" / "main.py"
    spec = importlib.util.spec_from_file_location(
        "llm_budget_main_under_test", main_path
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("invalid_budget", ["0", "-1", "not-an-integer"])
def test_invalid_budget_configuration_fails_at_startup(
    monkeypatch, invalid_budget
):
    install_isolated_state(monkeypatch)
    monkeypatch.setenv("LLM_GLOBAL_REQUEST_BUDGET", invalid_budget)

    with pytest.raises(
        ValueError,
        match="LLM_GLOBAL_REQUEST_BUDGET must be a positive integer",
    ):
        load_main_module(monkeypatch)

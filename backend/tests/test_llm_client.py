import asyncio
from typing import Any

import httpx
import pytest
from openai import APIStatusError, APITimeoutError
from pydantic import BaseModel, model_validator

from app.llm import client as llm_client
from app.llm.client import LLMError, generate_structured


class Result(BaseModel):
    answer: str


class RejectedResult(BaseModel):
    answer: str

    @model_validator(mode="after")
    def reject_answer(self):
        raise ValueError("rejected by local validation")


class FakeCompletion:
    def __init__(self, content: str | None, finish_reason: str = "stop") -> None:
        self.choices = [
            type(
                "Choice",
                (),
                {
                    "message": type("Message", (), {"content": content})(),
                    "finish_reason": finish_reason,
                },
            )()
        ]


class FakeCompletions:
    def __init__(self, outcomes: list[Any]) -> None:
        self.outcomes = outcomes
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> FakeCompletion:
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class FakeClient:
    def __init__(
        self,
        outcomes: list[Any],
        close_error: BaseException | None = None,
    ) -> None:
        self.chat = type("Chat", (), {"completions": FakeCompletions(outcomes)})()
        self.close_calls = 0
        self.close_error = close_error

    async def close(self) -> None:
        self.close_calls += 1
        if self.close_error is not None:
            raise self.close_error


def configure(monkeypatch: pytest.MonkeyPatch, fake: FakeClient) -> None:
    monkeypatch.setenv("LLM_API_KEY", "test-secret")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setattr(llm_client, "load_dotenv", lambda **kwargs: None)
    monkeypatch.setattr(llm_client, "AsyncOpenAI", lambda **kwargs: fake)


def timeout_error() -> APITimeoutError:
    request = httpx.Request("POST", "https://example.invalid")
    return APITimeoutError(request=request)


def status_error(status: int, body: dict[str, Any] | None = None) -> APIStatusError:
    request = httpx.Request("POST", "https://example.invalid")
    response = httpx.Response(status, request=request, json=body or {})
    return APIStatusError("private provider detail", response=response, body=body)


def run(coro):
    return asyncio.run(coro)


def test_success_uses_deepseek_chat_completions_and_validates(monkeypatch):
    fake = FakeClient([FakeCompletion('{"answer":"ok"}')])
    configure(monkeypatch, fake)
    constructor_options: dict[str, Any] = {}

    def make_client(**kwargs: Any) -> FakeClient:
        constructor_options.update(kwargs)
        return fake

    monkeypatch.setattr(llm_client, "AsyncOpenAI", make_client)
    dotenv_options: dict[str, Any] = {}

    def load_environment(**kwargs: Any) -> None:
        dotenv_options.update(kwargs)

    monkeypatch.setattr(llm_client, "load_dotenv", load_environment)

    result = run(
        generate_structured(
            system_prompt="Be useful.",
            user_prompt="Answer.",
            response_model=Result,
        )
    )

    assert result == Result(answer="ok")
    assert dotenv_options["override"] is False
    assert dotenv_options["dotenv_path"].name == ".env"
    assert dotenv_options["dotenv_path"].parent.name == "backend"
    assert constructor_options["api_key"] == "test-secret"
    assert constructor_options["base_url"] == "https://example.invalid/v1"
    assert constructor_options["timeout"] == 30
    assert constructor_options["max_retries"] == 0
    call = fake.chat.completions.calls[0]
    assert call["model"] == "test-model"
    assert call["response_format"] == {"type": "json_object"}
    assert call["max_tokens"] == 4096
    assert "JSON schema" in call["messages"][0]["content"]
    assert "Return only a valid JSON object" in call["messages"][0]["content"]
    assert fake.close_calls == 1

def test_custom_output_token_limit_is_forwarded(monkeypatch):
    fake = FakeClient([FakeCompletion('{"answer":"ok"}')])
    configure(monkeypatch, fake)

    result = run(
        generate_structured(
            system_prompt="Be useful.",
            user_prompt="Answer.",
            response_model=Result,
            max_tokens=8192,
        )
    )

    assert result == Result(answer="ok")
    assert len(fake.chat.completions.calls) == 1
    assert fake.chat.completions.calls[0]["max_tokens"] == 8192
    assert fake.close_calls == 1

def test_client_initialization_failure_is_safe(monkeypatch):
    configure(monkeypatch, FakeClient([]))

    def fail_initialization(**kwargs: Any) -> FakeClient:
        raise RuntimeError("private key and provider configuration detail")

    monkeypatch.setattr(llm_client, "AsyncOpenAI", fail_initialization)

    with pytest.raises(LLMError) as exc:
        run(
            generate_structured(
                system_prompt="", user_prompt="", response_model=Result
            )
        )

    assert exc.value.code == "configuration_error"
    assert str(exc.value) == "LLM client could not be initialized."
    assert "private key" not in str(exc.value)
    assert "provider configuration detail" not in str(exc.value)


def test_cleanup_failure_does_not_replace_successful_result(monkeypatch):
    fake = FakeClient(
        [FakeCompletion('{"answer":"validated"}')],
        close_error=RuntimeError("private cleanup detail"),
    )
    configure(monkeypatch, fake)

    result = run(
        generate_structured(
            system_prompt="", user_prompt="", response_model=Result
        )
    )

    assert result == Result(answer="validated")
    assert fake.close_calls == 1


def test_cleanup_failure_does_not_replace_request_error(monkeypatch):
    fake = FakeClient(
        [RuntimeError("private request detail")],
        close_error=RuntimeError("private cleanup detail"),
    )
    configure(monkeypatch, fake)

    with pytest.raises(LLMError) as exc:
        run(
            generate_structured(
                system_prompt="", user_prompt="", response_model=Result
            )
        )

    assert exc.value.code == "provider_error"
    assert str(exc.value) == "The LLM request failed."
    assert "private request detail" not in str(exc.value)
    assert "private cleanup detail" not in str(exc.value)
    assert fake.close_calls == 1


@pytest.mark.parametrize("cancel_during_cleanup", [False, True])
def test_cancellation_propagates(monkeypatch, cancel_during_cleanup):
    fake = FakeClient(
        [FakeCompletion('{"answer":"ok"}') if cancel_during_cleanup else asyncio.CancelledError()],
        close_error=asyncio.CancelledError() if cancel_during_cleanup else None,
    )
    configure(monkeypatch, fake)

    with pytest.raises(asyncio.CancelledError):
        run(
            generate_structured(
                system_prompt="", user_prompt="", response_model=Result
            )
        )

    assert fake.close_calls == 1


def test_missing_configuration_fails_without_provider_call(monkeypatch):
    for key in ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(llm_client, "load_dotenv", lambda **kwargs: None)

    with pytest.raises(LLMError) as exc:
        run(
            generate_structured(
                system_prompt="", user_prompt="", response_model=Result
            )
        )

    assert exc.value.code == "configuration_error"
    assert "test-secret" not in str(exc.value)


def test_timeout_retries_once_then_returns_safe_error(monkeypatch):
    fake = FakeClient([timeout_error(), timeout_error()])
    configure(monkeypatch, fake)
    sleeps: list[float] = []

    async def record_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(llm_client.asyncio, "sleep", record_sleep)

    async def invoke():
        with pytest.raises(LLMError) as exc:
            await generate_structured(
                system_prompt="private prompt", user_prompt="secret", response_model=Result
            )
        return exc.value

    error = run(invoke())

    assert error.code == "provider_unavailable"
    assert "private" not in str(error) and "secret" not in str(error)
    assert len(fake.chat.completions.calls) == 2
    assert sleeps == [llm_client._BACKOFF_SECONDS]


def test_permanent_authentication_failure_is_not_retried(monkeypatch):
    fake = FakeClient([status_error(401), FakeCompletion('{"answer":"unused"}')])
    configure(monkeypatch, fake)

    with pytest.raises(LLMError) as exc:
        run(
            generate_structured(
                system_prompt="", user_prompt="", response_model=Result
            )
        )

    assert exc.value.code == "provider_error"
    assert "private provider detail" not in str(exc.value)
    assert len(fake.chat.completions.calls) == 1


def test_server_failure_retries_once_then_succeeds(monkeypatch):
    fake = FakeClient([status_error(503), FakeCompletion('{"answer":"recovered"}')])
    configure(monkeypatch, fake)
    sleeps: list[float] = []

    async def record_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(llm_client.asyncio, "sleep", record_sleep)

    result = run(
        generate_structured(
            system_prompt="", user_prompt="", response_model=Result
        )
    )

    assert result == Result(answer="recovered")
    assert len(fake.chat.completions.calls) == 2
    assert sleeps == [llm_client._BACKOFF_SECONDS]


def test_invalid_model_is_not_retried(monkeypatch):
    fake = FakeClient([status_error(404), FakeCompletion('{"answer":"unused"}')])
    configure(monkeypatch, fake)

    with pytest.raises(LLMError) as exc:
        run(
            generate_structured(
                system_prompt="", user_prompt="", response_model=Result
            )
        )

    assert exc.value.code == "provider_error"
    assert len(fake.chat.completions.calls) == 1


def test_insufficient_balance_is_not_retried(monkeypatch):
    fake = FakeClient(
        [
            status_error(429, {"error": {"code": "insufficient_quota"}}),
            FakeCompletion('{"answer":"unused"}'),
        ]
    )
    configure(monkeypatch, fake)

    with pytest.raises(LLMError):
        run(
            generate_structured(
                system_prompt="", user_prompt="", response_model=Result
            )
        )

    assert len(fake.chat.completions.calls) == 1


@pytest.mark.parametrize(
    ("completion", "code"),
    [
        (FakeCompletion("   "), "invalid_output"),
        (FakeCompletion("not-json"), "invalid_output"),
        (FakeCompletion('{"answer":"partial"', "length"), "truncated_output"),
    ],
)
def test_rejects_blank_invalid_and_truncated_output(monkeypatch, completion, code):
    fake = FakeClient([completion])
    configure(monkeypatch, fake)

    with pytest.raises(LLMError) as exc:
        run(
            generate_structured(
                system_prompt="", user_prompt="", response_model=Result
            )
        )

    assert exc.value.code == code
    assert len(fake.chat.completions.calls) == 1


def test_pydantic_validation_failure_is_safe_and_not_retried(monkeypatch):
    fake = FakeClient([FakeCompletion('{"answer":"rejected"}')])
    configure(monkeypatch, fake)

    with pytest.raises(LLMError) as exc:
        run(
            generate_structured(
                system_prompt="", user_prompt="", response_model=RejectedResult
            )
        )

    assert exc.value.code == "invalid_output"
    assert "rejected by local validation" not in str(exc.value)
    assert len(fake.chat.completions.calls) == 1

"""Shared asynchronous client for structured DeepSeek responses."""

from __future__ import annotations

import asyncio
import json
import os
import logging

logger = logging.getLogger(__name__)

from pathlib import Path
from typing import TypeVar

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
)
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

_TIMEOUT_SECONDS = 30.0
_MAX_TOKENS = 4096
_MAX_ATTEMPTS = 2
_BACKOFF_SECONDS = 0.1
_RETRYABLE_STATUS_CODES = {408, 409, 429}


class LLMError(Exception):
    """Safe, caller-facing LLM failure with a stable error code."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def _configuration() -> tuple[str, str, str]:
    env_path = Path(__file__).resolve().parents[2] / ".env"
    load_dotenv(dotenv_path=env_path, override=False)

    api_key = os.getenv("LLM_API_KEY", "").strip()
    model = os.getenv("LLM_MODEL", "").strip()
    base_url = os.getenv("LLM_BASE_URL", "").strip()
    if not api_key or not model or not base_url:
        raise LLMError(
            "configuration_error",
            "LLM configuration is missing required settings.",
        )
    return api_key, model, base_url


def _contains_quota_failure(value: object) -> bool:
    if isinstance(value, dict):
        for key, item in value.items():
            if key.lower() in {"code", "type", "message"} and isinstance(item, str):
                normalized = item.lower()
                if any(term in normalized for term in ("insufficient_quota", "insufficient balance", "billing")):
                    return True
            if _contains_quota_failure(item):
                return True
    elif isinstance(value, list):
        return any(_contains_quota_failure(item) for item in value)
    return False


def _is_retryable(error: Exception) -> bool:
    if isinstance(error, (APIConnectionError, APITimeoutError, InternalServerError)):
        return True
    if isinstance(error, APIStatusError):
        if error.status_code == 429 and _contains_quota_failure(error.body):
            return False
        return error.status_code in _RETRYABLE_STATUS_CODES or error.status_code >= 500
    return False


async def generate_structured(
    *,
    system_prompt: str,
    user_prompt: str,
    response_model: type[T],
    max_tokens: int = _MAX_TOKENS,
) -> T:
    """Generate and validate a structured response using DeepSeek Chat Completions."""
    from app.security.concurrency import (
        LLM_CONCURRENCY_GUARD,
        deployment_security_enabled,
        max_concurrent_requests_from_environment,
    )

    acquired = False
    security_enabled = deployment_security_enabled()
    if security_enabled:
        maximum = max_concurrent_requests_from_environment()
        acquired = LLM_CONCURRENCY_GUARD.try_acquire(maximum)
        if not acquired:
            raise LLMError(
                "concurrency_limit_exceeded",
                "The LLM is handling its maximum number of concurrent requests.",
            )

    try:
        return await _generate_structured_operation(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=response_model,
            max_tokens=max_tokens,
        )
    finally:
        if acquired:
            LLM_CONCURRENCY_GUARD.release()


async def _generate_structured_operation(
    *,
    system_prompt: str,
    user_prompt: str,
    response_model: type[T],
    max_tokens: int = _MAX_TOKENS,
) -> T:
    from app.security.budget import (
        LLM_GLOBAL_REQUEST_BUDGET,
        global_request_budget_from_environment,
    )
    from app.security.concurrency import deployment_security_enabled

    attempt_budget = (
        global_request_budget_from_environment()
        if deployment_security_enabled()
        else None
    )
    api_key, model, base_url = _configuration()
    schema = response_model.model_json_schema()
    augmented_system_prompt = (
        f"{system_prompt}\n\n"
        "Return only a valid JSON object matching this JSON schema. "
        "Do not include markdown fences or explanatory text.\n"
        f"JSON schema:\n{json.dumps(schema, ensure_ascii=False)}"
    )

    try:
        client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=_TIMEOUT_SECONDS,
            max_retries=0,
        )
    except asyncio.CancelledError:
        raise
    except Exception:
        raise LLMError(
            "configuration_error",
            "LLM client could not be initialized.",
        ) from None

    try:
        for attempt in range(_MAX_ATTEMPTS):
            try:
                if (
                    attempt_budget is not None
                    and not LLM_GLOBAL_REQUEST_BUDGET.try_consume(attempt_budget)
                ):
                    raise LLMError(
                        "budget_exhausted",
                        "The LLM provider request budget has been exhausted.",
                    )
                completion = await client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": augmented_system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                    max_tokens=max_tokens,
                )
            except LLMError:
                raise
            except Exception as error:
                if _is_retryable(error) and attempt + 1 < _MAX_ATTEMPTS:
                    await asyncio.sleep(_BACKOFF_SECONDS * (attempt + 1))
                    continue
                if isinstance(error, (APIConnectionError, APITimeoutError)):
                    raise LLMError(
                        "provider_unavailable",
                        "The LLM provider could not be reached.",
                    ) from None
                if isinstance(error, APIStatusError) and error.status_code >= 500:
                    raise LLMError(
                        "provider_unavailable",
                        "The LLM provider encountered a temporary failure.",
                    ) from None
                if isinstance(error, APIStatusError):
                    raise LLMError(
                        "provider_error",
                        "The LLM provider rejected the request.",
                    ) from None
                raise LLMError(
                    "provider_error",
                    "The LLM request failed.",
                ) from None

            choice = completion.choices[0] if completion.choices else None
            if choice is None:
                raise LLMError("invalid_output", "The LLM returned no output.")
            if choice.finish_reason == "length":
                raise LLMError("truncated_output", "The LLM response was truncated.")
            content = choice.message.content
            if not isinstance(content, str) or not content.strip():
                raise LLMError("invalid_output", "The LLM returned blank output.")
            try:
                return response_model.model_validate_json(content)
            except ValidationError as error:
                diagnostics = [
                    {"loc": item["loc"], "type": item["type"]}
                    for item in error.errors(
                        include_input=False,
                        include_context=False,
                    )
                ]
                logger.warning(
                    "LLM output validation failed: model=%s diagnostics=%s",
                    response_model.__name__,
                    diagnostics,
                )
                raise LLMError(
                    "invalid_output",
                    "The LLM returned output that did not match the required schema.",
                ) from None
            except ValueError:
                logger.warning("LLM output parsing failed")
                raise LLMError(
                    "invalid_output",
                    "The LLM returned invalid JSON.",
                ) from None

        raise LLMError("provider_unavailable", "The LLM provider is unavailable.")
    finally:
        try:
            await client.close()
        except asyncio.CancelledError:
            raise
        except Exception:
            pass

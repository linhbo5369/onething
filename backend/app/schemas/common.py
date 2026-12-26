from typing import Any

from pydantic import BaseModel, Field


class SuccessCriterion(BaseModel):
    criterion_id: str
    description: str
    required: bool = True
    check_type: str
    expected: dict[str, Any]


class ErrorDetail(BaseModel):
    code: str
    message: str


class APIError(BaseModel):
    error: ErrorDetail
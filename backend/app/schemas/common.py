from typing import Any
from typing import Literal

from pydantic import BaseModel, Field


DataSource = Literal["ai", "fixture"]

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
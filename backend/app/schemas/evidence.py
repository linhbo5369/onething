from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import SuccessCriterion


class Challenge(BaseModel):
    challenge_id: str
    type: Literal["git", "mcq", "teach_back"]
    title: str
    instructions: str
    initial_state: dict[str, Any]
    success_criteria: list[SuccessCriterion]


class Evidence(BaseModel):
    evidence_id: str
    session_id: str
    challenge_id: str
    goal_version: int = Field(ge=1)
    criterion_id: str
    passed: bool
    feedback: str
    assisted: bool = False
    created_at: datetime


class ProofOfLearning(BaseModel):
    record_id: str
    session_id: str
    goal_version: int = Field(ge=1)
    challenge_id: str
    agreed_goal: str
    status: Literal["passed", "partial", "not_yet"]
    evidence: list[Evidence]
    created_at: datetime

class GitActionRequest(BaseModel):
    goal_version: int = Field(ge=1)
    challenge_id: str

    action: Literal[
        "status",
        "create_branch",
        "switch_branch",
        "stage",
        "unstage",
        "commit",
        "push",
        "create_pr",
        "reset",
    ]

    arguments: dict[str, Any] = Field(
        default_factory=dict
    )


class GitActionResponse(BaseModel):
    session_id: str
    challenge_id: str
    goal_version: int
    accepted: bool
    message: str
    state: dict[str, Any]


class AssessmentRequest(BaseModel):
    session_id: str
    challenge_id: str
    goal_version: int = Field(ge=1)

    answer: str | None = None
    selected_option_id: str | None = None
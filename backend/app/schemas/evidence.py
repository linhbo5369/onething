from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import SuccessCriterion


class MCQOption(BaseModel):
    option_id: str = Field(min_length=1)
    text: str = Field(min_length=1)


class MCQContent(BaseModel):
    question: str = Field(min_length=1)

    options: list[MCQOption] = Field(
        min_length=2,
        max_length=6,
    )

    correct_option_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_options(self) -> "MCQContent":
        option_ids = [
            option.option_id
            for option in self.options
        ]

        if len(option_ids) != len(set(option_ids)):
            raise ValueError(
                "MCQ option IDs must be unique."
            )

        if self.correct_option_id not in option_ids:
            raise ValueError(
                "Correct option ID must exist among options."
            )

        return self


class Challenge(BaseModel):
    challenge_id: str

    type: Literal["git", "mcq", "teach_back"]

    title: str

    instructions: str

    initial_state: dict[str, Any]

    success_criteria: list[SuccessCriterion] = Field(
        min_length=1
    )

    mcq: MCQContent | None = None

    @model_validator(mode="after")
    def validate_challenge(self) -> "Challenge":
        if self.type == "mcq" and self.mcq is None:
            raise ValueError(
                "MCQ challenge requires MCQ content."
            )

        if self.type != "mcq" and self.mcq is not None:
            raise ValueError(
                "Only MCQ challenges may contain MCQ content."
            )

        criterion_ids = [
            criterion.criterion_id
            for criterion in self.success_criteria
        ]

        if len(criterion_ids) != len(set(criterion_ids)):
            raise ValueError(
                "Criterion IDs must be unique."
            )

        if not any(
            criterion.required
            for criterion in self.success_criteria
        ):
            raise ValueError(
                "Challenge requires at least one required criterion."
            )

        return self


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
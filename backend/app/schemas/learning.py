from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.discovery import (
    LearningContract,
    KnowledgeGraph,
)
from app.schemas.evidence import Challenge
from app.schemas.common import DataSource


class LearningSession(BaseModel):
    session_id: str
    contract: LearningContract
    graph: KnowledgeGraph
    challenge: Challenge

    source: DataSource

    status: Literal[
        "active", "expired", "completed"
    ] = "active"
    started_at: datetime
    deadline_at: datetime
    remaining_seconds: int = Field(ge=0)
    current_node_id: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)

class CreateSessionRequest(BaseModel):
    contract_id: str
    goal_version: int = Field(ge=1)


class ReplanRequest(BaseModel):
    goal_version: int = Field(ge=1)
    graph_version: int = Field(ge=1)

    trigger: Literal[
        "time_shortage",
        "difficulty",
        "mastery_update",
        "manual",
    ]

    node_id: str | None = None

    mastery_estimate: float | None = Field(
        default=None, ge=0, le=1
    )

    remaining_minutes: int | None = Field(
        default=None, ge=0
    )


class ReplanResponse(BaseModel):
    session: LearningSession

    outcome: Literal[
        "replanned",
        "unchanged",
        "needs_negotiation",
    ]

    reason: str

    skipped_node_ids: list[str] = Field(
        default_factory=list
    )

    suggested_extra_minutes: int = Field(
        default=0, ge=0
    )


class ExtendRequest(BaseModel):
    goal_version: int = Field(ge=1)
    extra_minutes: int = Field(ge=1, le=90)


class CompleteNodeRequest(BaseModel):
    goal_version: int = Field(ge=1)
    graph_version: int = Field(ge=1)
    mastery_estimate: float | None = Field(
        default=None, ge=0, le=1
    )

class LessonContent(BaseModel):
    node_id: str = Field(min_length=1)

    title: str = Field(min_length=1)

    explanation: str = Field(min_length=1)

    examples: list[str] = Field(
        default_factory=list
    )

    key_takeaways: list[str] = Field(
        min_length=1
    )
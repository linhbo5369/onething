from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import SuccessCriterion
from app.schemas.evidence import Challenge


class LearningContract(BaseModel):
    contract_id: str
    contract_version: int = Field(default=1, ge=1)
    goal_version: int = Field(default=1, ge=1)
    topic: str
    agreed_goal: str
    time_budget_minutes: int = Field(ge=10, le=90)
    assessment_reserve_minutes: int = Field(ge=1)
    required_node_ids: list[str]
    challenge_id: str
    success_criteria: list[SuccessCriterion]


class KnowledgeNode(BaseModel):
    node_id: str
    title: str
    description: str
    estimated_minutes: int = Field(ge=1)
    prerequisite_ids: list[str] = Field(default_factory=list)
    importance: float = Field(ge=0, le=1)
    mastery_estimate: float = Field(ge=0, le=1)
    required: bool = False
    status: Literal[
        "pending", "active", "completed", "skipped"
    ] = "pending"
    evidence_ids: list[str] = Field(default_factory=list)


class KnowledgeGraph(BaseModel):
    contract_id: str
    goal_version: int = Field(default=1, ge=1)
    graph_version: int = Field(default=1, ge=1)
    nodes: list[KnowledgeNode]

class DiscoverRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=1000)
    time_budget_minutes: int | None = Field(
        default=None, ge=10, le=90
    )
    knowledge_level: Literal[
        "beginner", "intermediate", "advanced", "unknown"
    ] = "unknown"


class DiscoveryOption(BaseModel):
    option_id: str
    title: str
    description: str
    suggested_minutes: int = Field(ge=10, le=90)
    learning_outcome: str


class BlindSpot(BaseModel):
    topic: str
    reason: str


class DiscoverResponse(BaseModel):
    needs_clarification: bool
    message: str
    options: list[DiscoveryOption]
    blind_spots: list[BlindSpot]
    source: Literal["ai", "fixture"]


class DiagnoseRequest(BaseModel):
    topic: str
    learning_outcome: str
    knowledge_level: str
    answers: dict[str, str] = Field(default_factory=dict)


class DiagnosticQuestion(BaseModel):
    question_id: str
    question: str


class DiagnoseResponse(BaseModel):
    questions: list[DiagnosticQuestion]
    mastery_estimates: dict[str, float]
    blind_spots: list[BlindSpot]
    source: Literal["ai", "fixture"]


class ContractRequest(BaseModel):
    topic: str
    learning_outcome: str
    time_budget_minutes: int = Field(ge=10, le=90)
    mastery_estimates: dict[str, float] = Field(
        default_factory=dict
    )


class ContractResponse(BaseModel):
    contract: LearningContract
    graph: KnowledgeGraph
    challenge: Challenge
    source: Literal["ai", "fixture"]
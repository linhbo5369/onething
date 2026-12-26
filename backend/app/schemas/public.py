from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import (
    DataSource,
    SuccessCriterion,
)

from app.schemas.discovery import (
    LearningContract,
    KnowledgeGraph,
    ContractResponse,
)

from app.schemas.evidence import (
    Challenge,
    MCQOption,
)

from app.schemas.learning import (
    LearningSession,
    ReplanResponse,
)


class PublicSuccessCriterion(BaseModel):
    criterion_id: str
    description: str
    required: bool


class PublicMCQContent(BaseModel):
    question: str
    options: list[MCQOption]


class PublicChallenge(BaseModel):
    challenge_id: str
    type: Literal["git", "mcq", "teach_back"]
    title: str
    instructions: str

    success_criteria: list[PublicSuccessCriterion]

    mcq: PublicMCQContent | None = None


class PublicLearningContract(BaseModel):
    contract_id: str
    contract_version: int
    goal_version: int

    topic: str
    agreed_goal: str

    time_budget_minutes: int
    assessment_reserve_minutes: int

    required_node_ids: list[str]

    challenge_id: str

    success_criteria: list[PublicSuccessCriterion]


class PublicContractResponse(BaseModel):
    contract: PublicLearningContract
    graph: KnowledgeGraph
    challenge: PublicChallenge
    source: DataSource


class PublicLearningSession(BaseModel):
    session_id: str

    contract: PublicLearningContract
    graph: KnowledgeGraph
    challenge: PublicChallenge

    source: DataSource

    status: Literal[
        "active", "expired", "completed"
    ]

    started_at: datetime
    deadline_at: datetime

    remaining_seconds: int = Field(ge=0)

    current_node_id: str | None = None

    evidence_ids: list[str] = Field(
        default_factory=list
    )


class PublicReplanResponse(BaseModel):
    session: PublicLearningSession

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


def to_public_criterion(
    criterion: SuccessCriterion,
) -> PublicSuccessCriterion:
    return PublicSuccessCriterion(
        criterion_id=criterion.criterion_id,
        description=criterion.description,
        required=criterion.required,
    )


def to_public_challenge(
    challenge: Challenge,
) -> PublicChallenge:
    mcq = None

    if challenge.mcq is not None:
        mcq = PublicMCQContent(
            question=challenge.mcq.question,
            options=[
                MCQOption(
                    option_id=option.option_id,
                    text=option.text,
                )
                for option in challenge.mcq.options
            ],
        )

    return PublicChallenge(
        challenge_id=challenge.challenge_id,
        type=challenge.type,
        title=challenge.title,
        instructions=challenge.instructions,
        success_criteria=[
            to_public_criterion(criterion)
            for criterion in challenge.success_criteria
        ],
        mcq=mcq,
    )


def to_public_contract(
    contract: LearningContract,
) -> PublicLearningContract:
    return PublicLearningContract(
        contract_id=contract.contract_id,
        contract_version=contract.contract_version,
        goal_version=contract.goal_version,
        topic=contract.topic,
        agreed_goal=contract.agreed_goal,
        time_budget_minutes=contract.time_budget_minutes,
        assessment_reserve_minutes=(
            contract.assessment_reserve_minutes
        ),
        required_node_ids=list(
            contract.required_node_ids
        ),
        challenge_id=contract.challenge_id,
        success_criteria=[
            to_public_criterion(criterion)
            for criterion in contract.success_criteria
        ],
    )


def to_public_contract_response(
    response: ContractResponse,
) -> PublicContractResponse:
    return PublicContractResponse(
        contract=to_public_contract(
            response.contract
        ),
        graph=response.graph.model_copy(deep=True),
        challenge=to_public_challenge(
            response.challenge
        ),
        source=response.source,
    )

def to_public_session(
    session: LearningSession,
) -> PublicLearningSession:
    return PublicLearningSession(
        session_id=session.session_id,
        contract=to_public_contract(
            session.contract
        ),
        graph=session.graph.model_copy(deep=True),
        challenge=to_public_challenge(
            session.challenge
        ),
        source=session.source,
        status=session.status,
        started_at=session.started_at,
        deadline_at=session.deadline_at,
        remaining_seconds=session.remaining_seconds,
        current_node_id=session.current_node_id,
        evidence_ids=list(session.evidence_ids),
    )


def to_public_replan_response(
    response: ReplanResponse,
) -> PublicReplanResponse:
    return PublicReplanResponse(
        session=to_public_session(
            response.session
        ),
        outcome=response.outcome,
        reason=response.reason,
        skipped_node_ids=list(
            response.skipped_node_ids
        ),
        suggested_extra_minutes=(
            response.suggested_extra_minutes
        ),
    )
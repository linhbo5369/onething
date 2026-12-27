from __future__ import annotations

import logging
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError

from app.discovery.validators import validate_initial_graph
from app.llm.client import LLMError, generate_structured
from app.schemas.common import SuccessCriterion
from app.schemas.discovery import (
    ContractRequest,
    ContractResponse,
    DiagnoseRequest,
    DiagnoseResponse,
    DiscoverRequest,
    DiscoverResponse,
    KnowledgeGraph,
    KnowledgeNode,
    LearningContract,
)
from app.schemas.evidence import Challenge, MCQContent
from app.schemas.public import (
    PublicContractResponse,
    to_public_contract_response,
)
from app.store import store

router = APIRouter(tags=["discovery"])
logger = logging.getLogger(__name__)
class _DiscoveryGeneration(DiscoverResponse):
    source: Literal["ai", "fixture"] = "ai"

_SAFE_SCHEMA_FIELDS = {
    "agreed_goal",
    "assessment_reserve_minutes",
    "nodes",
    "node_id",
    "title",
    "description",
    "estimated_minutes",
    "prerequisite_ids",
    "importance",
    "mastery_estimate",
    "required",
    "required_node_ids",
    "success_criteria",
    "criterion_id",
    "check_type",
    "expected",
    "key_idea",
    "challenge",
    "type",
    "instructions",
    "mcq",
    "question",
    "options",
    "option_id",
    "text",
    "correct_option_id",
}


class _ContractDomainError(ValueError):
    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code
        super().__init__(reason_code)


class _GeneratedNode(BaseModel):
    node_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    estimated_minutes: int = Field(ge=1)
    prerequisite_ids: list[str] = Field(default_factory=list)
    importance: float = Field(ge=0, le=1)
    mastery_estimate: float = Field(ge=0, le=1)
    required: bool = False


class _GeneratedChallenge(BaseModel):
    type: str
    title: str = Field(min_length=1)
    instructions: str = Field(min_length=1)
    success_criteria: list[SuccessCriterion] = Field(min_length=1)
    mcq: MCQContent | None = None

    def validate_type(self) -> None:
        if self.type == "mcq" and self.mcq is None:
            raise ValueError("MCQ challenge requires MCQ content")
        if self.type == "teach_back" and self.mcq is not None:
            raise ValueError("Teach-back challenge cannot include MCQ content")


class _ContractGeneration(BaseModel):
    agreed_goal: str = Field(min_length=1)
    assessment_reserve_minutes: int = Field(ge=1)
    nodes: list[_GeneratedNode]
    required_node_ids: list[str] = Field(min_length=1)
    challenge: _GeneratedChallenge


def _safe_schema_diagnostics(error: ValidationError) -> list[dict[str, object]]:
    diagnostics: list[dict[str, object]] = []
    for item in error.errors(include_input=False):
        location = [
            part if isinstance(part, int) else part if part in _SAFE_SCHEMA_FIELDS else "<field>"
            for part in item.get("loc", ())
        ]
        diagnostics.append({"loc": location, "type": item.get("type", "unknown")})
    return diagnostics


def _safe_generation_error() -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "error": {
                "code": "AI_GENERATION_FAILED",
                "message": "AI generation is temporarily unavailable or returned invalid data.",
            }
        },
    )


def _is_valid_generated_challenge(challenge: _GeneratedChallenge) -> bool:
    return challenge.type == "mcq" and challenge.mcq is not None


def _criteria_match(
    contract_criteria: list[SuccessCriterion],
    challenge_criteria: list[SuccessCriterion],
) -> bool:
    contract_ids = [criterion.criterion_id for criterion in contract_criteria]
    challenge_ids = [criterion.criterion_id for criterion in challenge_criteria]
    if len(contract_ids) != len(set(contract_ids)):
        return False
    if len(challenge_ids) != len(set(challenge_ids)):
        return False

    contract_by_id = {criterion.criterion_id: criterion for criterion in contract_criteria}
    challenge_by_id = {criterion.criterion_id: criterion for criterion in challenge_criteria}
    if contract_by_id.keys() != challenge_by_id.keys():
        return False

    return all(
        (
            contract_by_id[criterion_id].description,
            contract_by_id[criterion_id].required,
            contract_by_id[criterion_id].check_type,
            contract_by_id[criterion_id].expected,
        )
        == (
            challenge_by_id[criterion_id].description,
            challenge_by_id[criterion_id].required,
            challenge_by_id[criterion_id].check_type,
            challenge_by_id[criterion_id].expected,
        )
        for criterion_id in contract_by_id
    )


def _build_contract_response(
    request: ContractRequest, generated: _ContractGeneration
) -> ContractResponse:
    if not generated.agreed_goal.strip():
        raise _ContractDomainError("graph")
    if not generated.assessment_reserve_minutes < request.time_budget_minutes:
        raise _ContractDomainError("budget")
    if generated.challenge.type not in {"mcq", "teach_back"}:
        raise _ContractDomainError("unsupported_challenge_type")
    if not _is_valid_generated_challenge(generated.challenge):
        raise _ContractDomainError("unsupported_challenge_type")

    canonical_criteria = generated.challenge.success_criteria

    criterion_ids = [
        criterion.criterion_id
        for criterion in canonical_criteria
    ]

    if len(criterion_ids) != len(set(criterion_ids)):
        raise _ContractDomainError("duplicate_criterion_id")

    if not any(criterion.required for criterion in canonical_criteria):
        raise _ContractDomainError("missing_required_criterion")

    if any(
        criterion.check_type != "mcq_correct"
        for criterion in canonical_criteria
    ):
        raise _ContractDomainError("unsupported_mcq_criterion")

    provider_node_ids = [node.node_id for node in generated.nodes]
    if len(provider_node_ids) != len(set(provider_node_ids)):
        raise ValueError("Generated node IDs must be unique")
    node_id_map = {provider_id: str(uuid4()) for provider_id in provider_node_ids}
    if any(node_id not in node_id_map for node_id in generated.required_node_ids):
        raise ValueError("Required nodes must reference generated graph nodes")
    if len(generated.required_node_ids) != len(set(generated.required_node_ids)):
        raise ValueError("Required node IDs must be unique")

    criterion_id_map = {
        criterion.criterion_id: str(uuid4())
        for criterion in canonical_criteria
    }

    contract_id = str(uuid4())
    challenge_id = str(uuid4())
    criteria = [
        criterion.model_copy(
            deep=True,
            update={
                "criterion_id": criterion_id_map[criterion.criterion_id]
            },
        )
        for criterion in canonical_criteria
    ]
    contract = LearningContract(
        contract_id=contract_id,
        contract_version=1,
        goal_version=1,
        topic=request.topic,
        agreed_goal=generated.agreed_goal.strip(),
        time_budget_minutes=request.time_budget_minutes,
        assessment_reserve_minutes=generated.assessment_reserve_minutes,
        required_node_ids=[node_id_map[node_id] for node_id in generated.required_node_ids],
        challenge_id=challenge_id,
        success_criteria=criteria,
    )
    graph = KnowledgeGraph(
        contract_id=contract_id,
        goal_version=1,
        graph_version=1,
        nodes=[
            KnowledgeNode(
                node_id=node_id_map[node.node_id],
                title=node.title,
                description=node.description,
                estimated_minutes=node.estimated_minutes,
                prerequisite_ids=[node_id_map.get(dep, dep) for dep in node.prerequisite_ids],
                importance=node.importance,
                # Learner-supplied estimates are not treated as demonstrated mastery.
                mastery_estimate=0.0,
                required=node.required,
                status="pending",
                evidence_ids=[],
            )
            for node in generated.nodes
        ],
    )
    mcq = generated.challenge.mcq
    if mcq is not None:
        option_id_map = {
            option.option_id: str(uuid4()) for option in mcq.options
        }
        mcq = mcq.model_copy(
            deep=True,
            update={
                "options": [
                    option.model_copy(
                        update={"option_id": option_id_map[option.option_id]}
                    )
                    for option in mcq.options
                ],
                "correct_option_id": option_id_map[mcq.correct_option_id],
            },
        )

    challenge = Challenge(
        challenge_id=challenge_id,
        type=generated.challenge.type,
        title=generated.challenge.title,
        instructions=generated.challenge.instructions,
        initial_state={},
        success_criteria=[criterion.model_copy(deep=True) for criterion in criteria],
        mcq=mcq,
    )
    response = ContractResponse(
        contract=contract,
        graph=graph,
        challenge=challenge,
        source="ai",
    )
    try:
        validate_initial_graph(response.contract, response.graph)
    except ValueError as error:
        budget_errors = {
            "Assessment reserve must be less than the time budget",
            "Required nodes and their prerequisites exceed the learning time budget",
        }
        reason_code = "budget" if str(error) in budget_errors else "graph"
        raise _ContractDomainError(reason_code) from None
    _validate_contract_consistency(response)
    return response


def _validate_contract_consistency(response: ContractResponse) -> None:
    contract = response.contract
    graph = response.graph
    challenge = response.challenge
    if contract.contract_id != graph.contract_id:
        raise _ContractDomainError("graph")
    if contract.goal_version != graph.goal_version:
        raise _ContractDomainError("graph")
    if contract.challenge_id != challenge.challenge_id:
        raise _ContractDomainError("graph")
    if not _criteria_match(contract.success_criteria, challenge.success_criteria):
        raise _ContractDomainError("criteria_mismatch")


@router.post("/discover", response_model=DiscoverResponse)
async def discover(request: DiscoverRequest) -> DiscoverResponse | JSONResponse:
    try:
        generated = await generate_structured(
            system_prompt=(
                "Generate useful learning options and likely blind spots for the topic. "
                "Use topic-appropriate options, and respect the learner's selected time budget."
            ),
            user_prompt=request.model_dump_json(),
            response_model=_DiscoveryGeneration,
        )
        result = generated.model_copy(deep=True, update={"source": "ai"})
        if request.time_budget_minutes is not None:
            result.options = [
                option.model_copy(update={"suggested_minutes": request.time_budget_minutes})
                for option in result.options
            ]
        return result
    except LLMError as error:
        logger.warning(
            "Discovery generation failed: code=%s",
            error.code,
        )
        return _safe_generation_error()
    except ValidationError as error:
        logger.warning(
            "Discovery schema validation failed: diagnostics=%s",
            _safe_schema_diagnostics(error),
        )
        return _safe_generation_error()
    except ValueError:
        logger.warning("Discovery validation failed")
        return _safe_generation_error()


@router.post("/diagnose", response_model=DiagnoseResponse)
async def diagnose(request: DiagnoseRequest) -> DiagnoseResponse | JSONResponse:
    has_answers = bool(request.answers)
    system_prompt = (
        "Diagnose learning needs for the supplied topic and learning outcome. "
        "With no answers, return useful diagnostic questions and no mastery estimates. "
        "With answers, infer tentative mastery estimates and blind spots only from those answers; "
        "self-reported or written answers are not verified achievement. Never claim mastery is proven."
    )
    try:
        generated = await generate_structured(
            system_prompt=system_prompt,
            user_prompt=request.model_dump_json(),
            response_model=DiagnoseResponse,
        )
        result = generated.model_copy(deep=True, update={"source": "ai"})
        if not has_answers:
            if not result.questions or result.mastery_estimates:
                raise ValueError("Question-only diagnosis returned invalid result data")
        elif any(not 0 <= estimate <= 1 for estimate in result.mastery_estimates.values()):
            raise ValueError("Mastery estimates must be between zero and one")
        return result
    except (LLMError, ValidationError, ValueError):
        return _safe_generation_error()


@router.post("/contract", response_model=PublicContractResponse)
async def create_contract(request: ContractRequest) -> PublicContractResponse | JSONResponse:
    try:
        generated = await generate_structured(
            system_prompt=(
                "Design a realistic learning goal, an initial 4-8 node "
                "acyclic learning graph, and an MCQ assessment challenge. "
                "Only generate mcq challenges; do not generate teach_back challenges. "
                "Include valid MCQ content with one correct option. "
                "Generate success_criteria only inside the challenge object. "
                "Do not generate a separate contract-level criteria list. "
                "Every criterion must use check_type mcq_correct. "
                "Use an empty expected object for MCQ criteria because the "
                "correct answer is defined by mcq.correct_option_id. "
                "Include at least one required criterion. "
                "Write success criteria as observable learning outcomes. "
                "Never reveal the correct MCQ answer, correct option text, "
                "or answer-specific hints in success criteria descriptions, "
                "the challenge title, or instructions. "
                "Ensure the question and criteria assess the agreed learning goal. "
                "Use unique provider-local node and criterion identifiers. "
                "Mark a realistic required-node set. "
                "Required nodes and all their prerequisites must fit in the "
                "learning time after the assessment reserve. "
                "Do not create Git simulation state. "
                "Keep descriptions concise and avoid redundant explanations."
            ),
            user_prompt=request.model_dump_json(),
            response_model=_ContractGeneration,
            max_tokens=8192,
        )
        internal = _build_contract_response(request, generated)
        store.save_contract(internal)
        return to_public_contract_response(internal)
    except LLMError as error:
        logger.warning("Contract generation failed: LLM error code=%s", error.code)
        return _safe_generation_error()
    except ValidationError as error:
        logger.warning(
            "Contract generation schema validation failed: diagnostics=%s",
            _safe_schema_diagnostics(error),
        )
        return _safe_generation_error()
    except _ContractDomainError as error:
        logger.warning(
            "Contract generation domain validation failed: reason_code=%s",
            error.reason_code,
        )
        return _safe_generation_error()
    except (ValueError, KeyError, TypeError):
        logger.warning(
            "Contract generation domain validation failed: reason_code=graph"
        )
        return _safe_generation_error()

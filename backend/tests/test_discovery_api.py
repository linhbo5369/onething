from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.discovery import router as discovery_router
from app.main import app
from app.schemas.discovery import (
    BlindSpot,
    DiagnoseResponse,
    DiscoveryOption,
    DiscoverResponse,
)
from app.schemas.evidence import MCQContent, MCQOption
from app.store import store


client = TestClient(app)


def _criterion(criterion_id: str = "criterion-local") -> dict[str, Any]:
    return {
        "criterion_id": criterion_id,
        "description": "Choose the correct explanation.",
        "required": True,
        "check_type": "mcq_correct",
        "expected": {},
    }


def _contract_generation(**overrides: Any) -> dict[str, Any]:
    criteria = [_criterion()]
    nodes = [
        {
            "node_id": node_id,
            "title": f"Topic step {node_id}",
            "description": f"Understand {node_id}.",
            "estimated_minutes": 3,
            "prerequisite_ids": prerequisites,
            "importance": 0.8,
            "mastery_estimate": 0.9,
            "required": required,
        }
        for node_id, prerequisites, required in [
            ("a", [], True),
            ("b", ["a"], True),
            ("c", ["a"], False),
            ("d", ["b", "c"], False),
        ]
    ]
    challenge = {
        "type": "mcq",
        "title": "Apply the concept",
        "instructions": "Choose the best answer.",
        "success_criteria": criteria,
        "mcq": {
            "question": "Which explanation is best?",
            "options": [
                {"option_id": "first", "text": "A plausible distractor."},
                {"option_id": "second", "text": "The correct explanation."},
            ],
            "correct_option_id": "second",
        },
    }
    result = {
        "agreed_goal": "Explain and apply the topic's core concept.",
        "assessment_reserve_minutes": 5,
        "nodes": nodes,
        "required_node_ids": ["a", "b"],
        "challenge": challenge,
    }
    result.update(overrides)
    return result


@pytest.fixture(autouse=True)
def clear_store() -> None:
    store.clear()


def mock_generation(monkeypatch: pytest.MonkeyPatch, result: Any) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    async def generate(**kwargs: Any) -> Any:
        calls.append(kwargs)
        value = result() if callable(result) else result
        model = kwargs["response_model"]
        return model.model_validate(value) if isinstance(value, dict) else value

    monkeypatch.setattr(discovery_router, "generate_structured", generate)
    return calls


def test_discovery_route_is_at_api_root_and_preserves_time(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_generation(
        monkeypatch,
        {
            "needs_clarification": False,
            "message": "Choose a practical path.",
            "options": [
                {
                    "option_id": "path-1",
                    "title": "Foundations",
                    "description": "Learn the core ideas.",
                    "suggested_minutes": 30,
                    "learning_outcome": "Explain the essentials.",
                }
            ],
            "blind_spots": [{"topic": "application", "reason": "Practice connecting ideas."}],
            "source": "fixture",
        },
    )

    response = client.post(
        "/api/discover",
        json={"topic": "Marine navigation", "time_budget_minutes": 20},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "ai"
    assert body["options"][0]["suggested_minutes"] == 20
    assert body["blind_spots"][0]["topic"] == "application"
    assert client.post("/api/discovery", json={"topic": "Marine navigation"}).status_code == 404


def test_diagnose_without_answers_returns_questions_not_mastery(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_generation(
        monkeypatch,
        DiagnoseResponse(
            questions=[{"question_id": "q1", "question": "How would you apply this?"}],
            mastery_estimates={},
            blind_spots=[BlindSpot(topic="application", reason="Needs a short check.")],
            source="ai",
        ),
    )

    response = client.post(
        "/api/diagnose",
        json={"topic": "Marine navigation", "learning_outcome": "Plot a safe route", "knowledge_level": "unknown"},
    )

    assert response.status_code == 200
    assert response.json()["questions"][0]["question_id"] == "q1"
    assert response.json()["mastery_estimates"] == {}


def test_diagnose_with_answers_returns_tentative_estimates(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = mock_generation(
        monkeypatch,
        DiagnoseResponse(
            questions=[],
            mastery_estimates={"route_planning": 0.6},
            blind_spots=[],
            source="ai",
        ),
    )

    response = client.post(
        "/api/diagnose",
        json={
            "topic": "Marine navigation",
            "learning_outcome": "Plot a safe route",
            "knowledge_level": "beginner",
            "answers": {"q1": "I check hazards before selecting a route."},
        },
    )

    assert response.status_code == 200
    assert response.json()["mastery_estimates"] == {"route_planning": 0.6}
    assert response.json()["source"] == "ai"
    assert "not verified achievement" in calls[0]["system_prompt"]


def test_contract_persists_internal_and_returns_private_fields_excluded(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = mock_generation(monkeypatch, _contract_generation())

    response = client.post(
        "/api/contract",
        json={
            "topic": "Marine navigation",
            "learning_outcome": "Plot a safe route using chart symbols",
            "time_budget_minutes": 30,
            "mastery_estimates": {"chart_symbols": 0.95},
        },
    )

    assert response.status_code == 200
    body = response.json()
    contract = body["contract"]
    challenge = body["challenge"]
    assert body["source"] == "ai"
    assert challenge["type"] == "mcq"
    assert "mcq" in calls[0]["system_prompt"].lower()
    assert "only generate mcq" in calls[0]["system_prompt"].lower()
    assert "do not generate teach_back challenges" in calls[0]["system_prompt"].lower()
    assert contract["contract_id"] == body["graph"]["contract_id"]
    assert contract["contract_id"] != "contract-local"
    assert contract["goal_version"] == body["graph"]["goal_version"] == 1
    assert contract["challenge_id"] == challenge["challenge_id"]
    assert contract["success_criteria"] == challenge["success_criteria"]
    assert all(node["mastery_estimate"] == 0 for node in body["graph"]["nodes"])
    assert set(body["contract"]["required_node_ids"]) == {
        node["node_id"] for node in body["graph"]["nodes"] if node["required"]
    }

    def assert_public(value: Any) -> None:
        if isinstance(value, dict):
            assert {"expected", "check_type", "correct_option_id", "initial_state"}.isdisjoint(value)
            for nested in value.values():
                assert_public(nested)
        elif isinstance(value, list):
            for nested in value:
                assert_public(nested)

    assert_public(body)
    stored = store.get_contract(contract["contract_id"])
    assert stored is not None and stored.source == "ai"
    assert stored.challenge.mcq is not None
    correct_option = next(
        option
        for option in stored.challenge.mcq.options
        if option.option_id == stored.challenge.mcq.correct_option_id
    )
    assert correct_option.text == "The correct explanation."
    assert stored.challenge.mcq.correct_option_id != "second"
    assert stored.challenge.initial_state == {}


def test_contract_uses_single_canonical_criteria_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    criteria = [
        {**_criterion("first"), "description": "First criterion."},
        {**_criterion("second"), "description": "Second criterion."},
    ]

    generation = _contract_generation(
        challenge={
            **_contract_generation()["challenge"],
            "success_criteria": criteria,
        },
    )

    assert "success_criteria" not in generation

    mock_generation(monkeypatch, generation)

    response = client.post(
        "/api/contract",
        json={
            "topic": "X",
            "learning_outcome": "Y",
            "time_budget_minutes": 30,
        },
    )

    assert response.status_code == 200

    body = response.json()
    stored = store.get_contract(body["contract"]["contract_id"])

    assert stored is not None
    assert stored.contract.success_criteria == stored.challenge.success_criteria

    assert [
        criterion.description
        for criterion in stored.contract.success_criteria
    ] == [
        "First criterion.",
        "Second criterion.",
    ]

    assert (
        body["contract"]["success_criteria"]
        == body["challenge"]["success_criteria"]
    )

    for criterion in stored.contract.success_criteria:
        assert criterion.check_type == "mcq_correct"
        assert criterion.criterion_id not in {"first", "second"}

    for criterion in body["challenge"]["success_criteria"]:
        assert "check_type" not in criterion
        assert "expected" not in criterion

@pytest.mark.parametrize(
    ("criteria", "reason_code"),
    [
        (
            [_criterion("first"), _criterion("first")],
            "duplicate_criterion_id",
        ),
        (
            [{**_criterion(), "required": False}],
            "missing_required_criterion",
        ),
        (
            [{**_criterion(), "check_type": "semantic"}],
            "unsupported_mcq_criterion",
        ),
        (
            [{**_criterion(), "check_type": "rubric"}],
            "unsupported_mcq_criterion",
        ),
    ],
    ids=[
        "duplicate-id",
        "no-required-criterion",
        "semantic-criterion",
        "rubric-criterion",
    ],
)
def test_contract_rejects_invalid_canonical_criteria(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    criteria: list[dict[str, Any]],
    reason_code: str,
) -> None:
    generation = _contract_generation(
        challenge={
            **_contract_generation()["challenge"],
            "success_criteria": criteria,
        },
    )

    mock_generation(monkeypatch, generation)

    response = client.post(
        "/api/contract",
        json={
            "topic": "X",
            "learning_outcome": "Y",
            "time_budget_minutes": 30,
        },
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "AI_GENERATION_FAILED"
    assert f"reason_code={reason_code}" in caplog.text
    assert store.contracts == {}

@pytest.mark.parametrize(
    ("generation", "request_payload", "error_code", "reason_code"),
    [
        (
            _contract_generation(
                nodes=[
                    {**node, "prerequisite_ids": (["b"] if node["node_id"] == "a" else (["a"] if node["node_id"] == "b" else node["prerequisite_ids"]))}
                    for node in _contract_generation()["nodes"]
                ]
            ),
            {"topic": "X", "learning_outcome": "Y", "time_budget_minutes": 30},
            "AI_GENERATION_FAILED",
            "graph",
        ),
        (
            _contract_generation(assessment_reserve_minutes=10),
            {"topic": "X", "learning_outcome": "Y", "time_budget_minutes": 10},
            "AI_GENERATION_FAILED",
            "budget",
        ),
    ],
)
def test_invalid_contract_generations_return_503_without_saving(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    generation: dict[str, Any],
    request_payload: dict[str, Any],
    error_code: str,
    reason_code: str,
) -> None:
    mock_generation(monkeypatch, generation)

    response = client.post("/api/contract", json=request_payload)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == error_code
    assert f"reason_code={reason_code}" in caplog.text
    assert "Marine navigation" not in caplog.text
    assert "Explain the concept accurately." not in caplog.text
    assert store.contracts == {}


def test_teach_back_contract_generation_is_rejected_without_saving(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    generation = _contract_generation()
    generation["challenge"] = {
        **generation["challenge"],
        "type": "teach_back",
        "mcq": None,
    }
    mock_generation(monkeypatch, generation)

    response = client.post(
        "/api/contract",
        json={"topic": "Marine navigation", "learning_outcome": "Plot a safe route", "time_budget_minutes": 30},
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "AI_GENERATION_FAILED"
    assert "reason_code=unsupported_challenge_type" in caplog.text
    assert "teach_back" not in caplog.text
    assert store.contracts == {}


def test_schema_failure_logs_only_locations_and_types(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    invalid_generation = _contract_generation()
    invalid_generation["nodes"][0]["estimated_minutes"] = "private schema payload"
    invalid_generation["nodes"][0]["title"] = "private generated content"

    async def fail(**kwargs: Any) -> Any:
        return discovery_router._ContractGeneration.model_validate(invalid_generation)

    monkeypatch.setattr(discovery_router, "generate_structured", fail)
    response = client.post(
        "/api/contract",
        json={"topic": "Private learner topic", "learning_outcome": "Learn", "time_budget_minutes": 20},
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "AI_GENERATION_FAILED"
    assert "estimated_minutes" in caplog.text
    assert "int_parsing" in caplog.text
    assert "private schema payload" not in caplog.text
    assert "private generated content" not in caplog.text
    assert "Private learner topic" not in caplog.text
    assert "Input should be" not in caplog.text
    assert store.contracts == {}


def test_generation_failure_is_safe_503_and_does_not_save(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def fail(**kwargs: Any) -> Any:
        raise discovery_router.LLMError("provider_error", "private provider response")

    monkeypatch.setattr(discovery_router, "generate_structured", fail)
    response = client.post(
        "/api/contract",
        json={"topic": "Arbitrary topic", "learning_outcome": "Learn", "time_budget_minutes": 20},
    )

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "AI_GENERATION_FAILED",
            "message": "AI generation is temporarily unavailable or returned invalid data.",
        }
    }
    assert "private provider response" not in response.text
    assert "provider_error" in caplog.text
    assert "private provider response" not in caplog.text
    assert store.contracts == {}


def test_request_validation_is_not_reported_as_ai_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = mock_generation(monkeypatch, _contract_generation())
    response = client.post(
        "/api/contract",
        json={"topic": "X", "learning_outcome": "Y", "time_budget_minutes": 2},
    )

    assert response.status_code == 422
    assert "AI_GENERATION_FAILED" not in response.text
    assert calls == []

def test_final_consistency_rejects_divergent_criteria(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_generation(monkeypatch, _contract_generation())

    response = client.post(
        "/api/contract",
        json={
            "topic": "Python",
            "learning_outcome": "Understand dictionaries",
            "time_budget_minutes": 30,
        },
    )

    assert response.status_code == 200

    stored = store.get_contract(
        response.json()["contract"]["contract_id"]
    )

    assert stored is not None

    stored.challenge.success_criteria[0].description = (
        "Conflicting criterion"
    )

    with pytest.raises(
        discovery_router._ContractDomainError,
        match="criteria_mismatch",
    ):
        discovery_router._validate_contract_consistency(stored)

def test_generated_mcq_contract_supports_assessment_and_proof(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_generation(monkeypatch, _contract_generation())

    contract_response = client.post(
        "/api/contract",
        json={
            "topic": "Python",
            "learning_outcome": "Understand dictionaries",
            "time_budget_minutes": 30,
        },
    )

    assert contract_response.status_code == 200
    contract = contract_response.json()

    session_response = client.post(
        "/api/session",
        json={
            "contract_id": contract["contract"]["contract_id"],
            "goal_version": contract["contract"]["goal_version"],
        },
    )

    assert session_response.status_code == 201
    session = session_response.json()
    session_id = session["session_id"]

    options = contract["challenge"]["mcq"]["options"]

    payload = {
        "session_id": session_id,
        "challenge_id": session["challenge"]["challenge_id"],
        "goal_version": session["contract"]["goal_version"],
        "selected_option_id": options[0]["option_id"],
    }

    failed = client.post("/api/assessment", json=payload)

    assert failed.status_code == 200
    assert failed.json()["status"] == "not_yet"
    assert failed.json()["evidence"][0]["passed"] is False

    active_session = client.get(f"/api/session/{session_id}")

    assert active_session.json()["status"] == "active"

    payload["selected_option_id"] = options[1]["option_id"]

    passed = client.post("/api/assessment", json=payload)

    assert passed.status_code == 200
    assert passed.json()["status"] == "passed"
    assert passed.json()["evidence"][0]["passed"] is True

    completed_session = client.get(f"/api/session/{session_id}")

    assert completed_session.json()["status"] == "completed"

    record_id = passed.json()["record_id"]

    record = client.get(f"/api/record/{record_id}")

    assert record.status_code == 200
    assert record.json() == passed.json()

def test_discovery_accepts_generated_output_without_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_generation(
        monkeypatch,
        {
            "needs_clarification": False,
            "message": "Choose a practical path.",
            "options": [
                {
                    "option_id": "path-1",
                    "title": "Foundations",
                    "description": "Learn the core ideas.",
                    "suggested_minutes": 20,
                    "learning_outcome": "Explain the essentials.",
                }
            ],
            "blind_spots": [],
        },
    )

    response = client.post(
        "/api/discover",
        json={"topic": "Cornell notes", "time_budget_minutes": 20},
    )

    assert response.status_code == 200
    assert response.json()["source"] == "ai"
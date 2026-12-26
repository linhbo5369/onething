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
        "description": "Explain the concept accurately.",
        "required": True,
        "check_type": "semantic",
        "expected": {"key_idea": "core concept"},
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
        "success_criteria": criteria,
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
    mock_generation(monkeypatch, _contract_generation())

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


@pytest.mark.parametrize(
    ("generation", "request_payload", "error_code"),
    [
        (
            _contract_generation(challenge={**_contract_generation()["challenge"], "success_criteria": [_criterion("different")]}),
            {"topic": "X", "learning_outcome": "Y", "time_budget_minutes": 30},
            "AI_GENERATION_FAILED",
        ),
        (
            _contract_generation(
                nodes=[
                    {**node, "prerequisite_ids": (["b"] if node["node_id"] == "a" else (["a"] if node["node_id"] == "b" else node["prerequisite_ids"]))}
                    for node in _contract_generation()["nodes"]
                ]
            ),
            {"topic": "X", "learning_outcome": "Y", "time_budget_minutes": 30},
            "AI_GENERATION_FAILED",
        ),
        (
            _contract_generation(assessment_reserve_minutes=10),
            {"topic": "X", "learning_outcome": "Y", "time_budget_minutes": 10},
            "AI_GENERATION_FAILED",
        ),
    ],
)
def test_invalid_contract_generations_return_503_without_saving(
    monkeypatch: pytest.MonkeyPatch,
    generation: dict[str, Any],
    request_payload: dict[str, Any],
    error_code: str,
) -> None:
    mock_generation(monkeypatch, generation)

    response = client.post("/api/contract", json=request_payload)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == error_code
    assert store.contracts == {}


def test_generation_failure_is_safe_503_and_does_not_save(monkeypatch: pytest.MonkeyPatch) -> None:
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

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.learning.service import SessionError, SessionService
from app.schemas.discovery import ContractResponse
from app.schemas.learning import (
    CompleteNodeRequest,
    CreateSessionRequest,
    ExtendRequest,
)
from app.store import InMemoryStore


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "fixtures" / "git_session.json"


@pytest.fixture
def store():
    return InMemoryStore()


@pytest.fixture
def contract_data():
    return ContractResponse.model_validate(
        json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    )


@pytest.fixture
def service(store, contract_data):
    store.save_contract(contract_data)
    return SessionService(store)


@pytest.fixture
def create_request(contract_data):
    return CreateSessionRequest(
        contract_id=contract_data.contract.contract_id,
        goal_version=contract_data.contract.goal_version,
    )


def test_create_session_initializes_active_node_and_practice(
    service, store, contract_data, create_request
):
    session = service.create_session(create_request)

    assert session.status == "active"
    assert session.current_node_id == "repo"
    assert session.graph.nodes[0].status == "active"
    assert all(node.status == "pending" for node in session.graph.nodes[1:])
    assert session.remaining_seconds == contract_data.contract.time_budget_minutes * 60
    assert session.deadline_at - session.started_at == timedelta(
        minutes=contract_data.contract.time_budget_minutes
    )
    assert store.get_session(session.session_id) == session
    assert store.get_practice_state(session.session_id) == contract_data.challenge.initial_state


def test_create_session_rejects_missing_contract(service):
    with pytest.raises(SessionError) as error:
        service.create_session(
            CreateSessionRequest(contract_id="missing", goal_version=1)
        )

    assert error.value.code == "CONTRACT_NOT_FOUND"
    assert error.value.status_code == 404


def test_create_session_rejects_stale_goal_version(service, contract_data):
    with pytest.raises(SessionError) as error:
        service.create_session(
            CreateSessionRequest(
                contract_id=contract_data.contract.contract_id,
                goal_version=contract_data.contract.goal_version + 1,
            )
        )

    assert error.value.code == "STALE_GOAL_VERSION"
    assert error.value.status_code == 409


def test_complete_node_advances_in_prerequisite_order(
    service, create_request
):
    session = service.create_session(create_request)
    initial_version = session.graph.graph_version

    session = service.complete_node(
        session.session_id,
        "repo",
        CompleteNodeRequest(
            goal_version=session.contract.goal_version,
            graph_version=session.graph.graph_version,
        ),
    )

    assert session.current_node_id == "branch"
    assert session.graph.nodes[0].status == "completed"
    assert next(node for node in session.graph.nodes if node.node_id == "branch").status == "active"
    assert session.graph.graph_version == initial_version + 1

    session = service.complete_node(
        session.session_id,
        "branch",
        CompleteNodeRequest(
            goal_version=session.contract.goal_version,
            graph_version=session.graph.graph_version,
        ),
    )

    assert session.current_node_id == "staging"
    assert session.graph.graph_version == initial_version + 2


def test_complete_node_rejects_unmet_prerequisite(service, create_request):
    session = service.create_session(create_request)

    with pytest.raises(SessionError) as error:
        service.complete_node(
            session.session_id,
            "branch",
            CompleteNodeRequest(
                goal_version=session.contract.goal_version,
                graph_version=session.graph.graph_version,
            ),
        )

    assert error.value.code == "PREREQUISITES_NOT_MET"
    assert error.value.status_code == 409


def test_get_session_expires_at_deadline_then_extension_reactivates(
    service, store, create_request, monkeypatch
):
    now = datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc)
    monkeypatch.setattr(service, "_now", lambda: now)
    session = service.create_session(create_request)
    session.deadline_at = now - timedelta(seconds=1)
    store.save_session(session)

    expired = service.get_session(session.session_id)

    assert expired.status == "expired"
    assert expired.remaining_seconds == 0

    extended = service.extend_session(
        session.session_id,
        ExtendRequest(
            goal_version=session.contract.goal_version,
            extra_minutes=5,
        ),
    )

    assert extended.status == "active"
    assert extended.deadline_at == now + timedelta(minutes=5)
    assert extended.remaining_seconds == 300
    assert store.get_session(session.session_id) == extended


def test_get_unknown_session_returns_not_found(service):
    with pytest.raises(SessionError) as error:
        service.get_session("missing")

    assert error.value.code == "SESSION_NOT_FOUND"
    assert error.value.status_code == 404


@pytest.fixture
def deterministic_service(service, monkeypatch):
    now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(service, "_now", lambda: now)
    return service, now


def test_sessions_have_independent_practice_state(
    deterministic_service, store, create_request
):
    service, _ = deterministic_service
    first = service.create_session(create_request)
    second = service.create_session(create_request)

    first_state = store.get_practice_state(first.session_id)
    first_state["staged_files"].append("README.md")
    store.save_practice_state(first.session_id, first_state)

    assert first.session_id != second.session_id
    assert store.get_practice_state(first.session_id)["staged_files"] == [
        "README.md"
    ]
    assert store.get_practice_state(second.session_id) == (
        second.challenge.initial_state
    )
    assert store.get_session(first.session_id).session_id == first.session_id
    assert store.get_session(second.session_id).session_id == second.session_id
    assert store.get_practice_state(second.session_id) != first_state


def test_complete_node_rejects_stale_graph_version(
    deterministic_service, create_request
):
    service, _ = deterministic_service
    session = service.create_session(create_request)

    with pytest.raises(SessionError) as error:
        service.complete_node(
            session.session_id,
            session.current_node_id,
            CompleteNodeRequest(
                goal_version=session.contract.goal_version,
                graph_version=session.graph.graph_version + 1,
            ),
        )

    assert error.value.code == "STALE_GRAPH_VERSION"
    assert error.value.status_code == 409


def test_complete_node_rejects_stale_goal_version(
    deterministic_service, create_request
):
    service, _ = deterministic_service
    session = service.create_session(create_request)

    with pytest.raises(SessionError) as error:
        service.complete_node(
            session.session_id,
            session.current_node_id,
            CompleteNodeRequest(
                goal_version=session.contract.goal_version + 1,
                graph_version=session.graph.graph_version,
            ),
        )

    assert error.value.code == "STALE_GOAL_VERSION"
    assert error.value.status_code == 409


def test_complete_node_rejects_missing_node(
    deterministic_service, create_request
):
    service, _ = deterministic_service
    session = service.create_session(create_request)

    with pytest.raises(SessionError) as error:
        service.complete_node(
            session.session_id,
            "not-a-node",
            CompleteNodeRequest(
                goal_version=session.contract.goal_version,
                graph_version=session.graph.graph_version,
            ),
        )

    assert error.value.code == "NODE_NOT_FOUND"
    assert error.value.status_code == 404


def test_complete_node_rejects_inactive_session(
    deterministic_service, store, create_request
):
    service, now = deterministic_service
    session = service.create_session(create_request)
    session.deadline_at = now
    store.save_session(session)

    with pytest.raises(SessionError) as error:
        service.complete_node(
            session.session_id,
            session.current_node_id,
            CompleteNodeRequest(
                goal_version=session.contract.goal_version,
                graph_version=session.graph.graph_version,
            ),
        )

    assert error.value.code == "SESSION_NOT_ACTIVE"
    assert error.value.status_code == 409
    assert store.get_session(session.session_id).status == "expired"


def test_complete_node_updates_mastery_estimate(
    deterministic_service, create_request
):
    service, _ = deterministic_service
    session = service.create_session(create_request)
    estimate = 0.87

    updated = service.complete_node(
        session.session_id,
        session.current_node_id,
        CompleteNodeRequest(
            goal_version=session.contract.goal_version,
            graph_version=session.graph.graph_version,
            mastery_estimate=estimate,
        ),
    )

    assert updated.graph.nodes[0].mastery_estimate == estimate


def test_completing_all_nodes_does_not_complete_session(
    deterministic_service, create_request
):
    service, _ = deterministic_service
    session = service.create_session(create_request)

    for node_id in [node.node_id for node in session.graph.nodes]:
        session = service.complete_node(
            session.session_id,
            node_id,
            CompleteNodeRequest(
                goal_version=session.contract.goal_version,
                graph_version=session.graph.graph_version,
            ),
        )

    assert all(node.status == "completed" for node in session.graph.nodes)
    assert session.current_node_id is None
    assert session.status == "active"


def test_active_session_extension_preserves_graph_and_practice(
    deterministic_service, store, create_request
):
    service, now = deterministic_service
    session = service.create_session(create_request)
    session = service.complete_node(
        session.session_id,
        session.current_node_id,
        CompleteNodeRequest(
            goal_version=session.contract.goal_version,
            graph_version=session.graph.graph_version,
            mastery_estimate=0.73,
        ),
    )
    state = store.get_practice_state(session.session_id)
    state["staged_files"].append("README.md")
    store.save_practice_state(session.session_id, state)
    graph_before = session.graph.model_copy(deep=True)

    extended = service.extend_session(
        session.session_id,
        ExtendRequest(
            goal_version=session.contract.goal_version,
            extra_minutes=7,
        ),
    )

    assert extended.status == "active"
    assert extended.deadline_at == now + timedelta(minutes=37)
    assert extended.graph == graph_before
    assert store.get_practice_state(session.session_id) == state


def test_completed_session_extension_is_rejected(
    deterministic_service, store, create_request
):
    service, _ = deterministic_service
    session = service.create_session(create_request)
    session.status = "completed"
    store.save_session(session)

    with pytest.raises(SessionError) as error:
        service.extend_session(
            session.session_id,
            ExtendRequest(
                goal_version=session.contract.goal_version,
                extra_minutes=5,
            ),
        )

    assert error.value.code == "SESSION_ALREADY_COMPLETED"
    assert error.value.status_code == 409


def test_extension_rejects_stale_goal_version(
    deterministic_service, create_request
):
    service, _ = deterministic_service
    session = service.create_session(create_request)

    with pytest.raises(SessionError) as error:
        service.extend_session(
            session.session_id,
            ExtendRequest(
                goal_version=session.contract.goal_version + 1,
                extra_minutes=5,
            ),
        )

    assert error.value.code == "STALE_GOAL_VERSION"
    assert error.value.status_code == 409


def _mcq_contract_data(contract_data):
    data = contract_data.model_dump(mode="json")
    challenge = {
        "challenge_id": "synthetic_mcq",
        "type": "mcq",
        "title": "Synthetic MCQ",
        "instructions": "Choose the best answer.",
        "initial_state": {"private_seed": "DO_NOT_EXPOSE"},
        "mcq": {
            "question": "Which option is correct?",
            "options": [
                {"option_id": "a", "text": "Incorrect"},
                {"option_id": "b", "text": "Correct"},
            ],
            "correct_option_id": "b",
        },
        "success_criteria": [
            {
                "criterion_id": "answer",
                "description": "Select the answer.",
                "required": True,
                "check_type": "mcq_correct",
                "expected": {"answer": "Correct"},
            }
        ],
    }
    data["challenge"] = challenge
    data["contract"]["challenge_id"] = challenge["challenge_id"]
    data["contract"]["success_criteria"] = challenge["success_criteria"]
    return ContractResponse.model_validate(data)


def _assert_no_private_response_fields(value):
    private_fields = {
        "correct_option_id",
        "expected",
        "check_type",
        "initial_state",
    }
    if isinstance(value, dict):
        assert private_fields.isdisjoint(value)
        for nested in value.values():
            _assert_no_private_response_fields(nested)
    elif isinstance(value, list):
        for nested in value:
            _assert_no_private_response_fields(nested)


@pytest.fixture
def session_api(service, contract_data, monkeypatch):
    from fastapi.testclient import TestClient

    from app.learning import router as learning_router
    from app.main import app

    now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(service, "_now", lambda: now)
    monkeypatch.setattr(learning_router, "session_service", service)
    service.store.save_contract(_mcq_contract_data(contract_data))
    return TestClient(app), service


def test_session_api_create_and_get_hide_answer_and_private_fields(session_api):
    client, service = session_api
    contract = service.store.get_contract("contract_git_001")
    response = client.post(
        "/api/session",
        json={
            "contract_id": contract.contract.contract_id,
            "goal_version": contract.contract.goal_version,
        },
    )

    assert response.status_code == 201
    created = response.json()
    assert created["status"] == "active"
    _assert_no_private_response_fields(created)
    assert "Correct" in str(created["challenge"]["mcq"]["options"])
    assert "DO_NOT_EXPOSE" not in response.text

    fetched = client.get(f"/api/session/{created['session_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["session_id"] == created["session_id"]
    _assert_no_private_response_fields(fetched.json())


def test_session_api_returns_structured_404_409_and_422(session_api):
    client, service = session_api
    missing = client.get("/api/session/missing")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "SESSION_NOT_FOUND"
    assert set(missing.json()) == {"error"}

    contract = service.store.get_contract("contract_git_001")
    stale_goal = client.post(
        "/api/session",
        json={
            "contract_id": contract.contract.contract_id,
            "goal_version": contract.contract.goal_version + 1,
        },
    )
    assert stale_goal.status_code == 409
    assert stale_goal.json()["error"]["code"] == "STALE_GOAL_VERSION"
    assert set(stale_goal.json()) == {"error"}

    invalid = client.post(
        "/api/session",
        json={
            "contract_id": contract.contract.contract_id,
            "goal_version": 0,
        },
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "VALIDATION_ERROR"
    assert set(invalid.json()) == {"error"}

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.learning import lesson as lesson_module
from app.learning import router as learning_router
from app.learning.service import SessionService
from app.llm.client import LLMError
from app.main import app
from app.schemas.discovery import ContractResponse
from app.schemas.learning import LessonContent
from app.store import InMemoryStore


FIXTURE_PATH = (
    Path(__file__).resolve().parents[2]
    / "fixtures"
    / "git_session.json"
)

NOW = datetime(
    2026, 6, 1, 12, 0,
    tzinfo=timezone.utc,
)


@pytest.fixture
def api(monkeypatch):
    store = InMemoryStore()

    data = ContractResponse.model_validate(
        json.loads(
            FIXTURE_PATH.read_text(encoding="utf-8")
        )
    )

    store.save_contract(data)

    service = SessionService(store)

    monkeypatch.setattr(
        service,
        "_now",
        lambda: NOW,
    )

    monkeypatch.setattr(
        learning_router,
        "session_service",
        service,
    )

    with TestClient(app) as client:
        yield client, service, store


def create_session(client):
    response = client.post(
        "/api/session",
        json={
            "contract_id": "contract_git_001",
            "goal_version": 1,
        },
    )

    assert response.status_code == 201, response.text

    return response.json()


@pytest.fixture
def session(api):
    client, _, _ = api

    return create_session(client)


@pytest.fixture
def mock_llm(monkeypatch):
    calls = []

    async def fake_generate(**kwargs):
        calls.append(kwargs)

        context = json.loads(
            kwargs["user_prompt"].split("\n", 1)[1]
        )

        return LessonContent(
            node_id=context["node_id"],
            title="Generated lesson",
            explanation="Generated explanation",
            examples=["Example"],
            key_takeaways=["Takeaway"],
        )

    monkeypatch.setattr(
        lesson_module,
        "generate_structured",
        fake_generate,
    )

    return calls


def lesson_url(session, node_id=None):
    if node_id is None:
        node_id = session["current_node_id"]

    return (
        f"/api/session/{session['session_id']}"
        f"/nodes/{node_id}/lesson"
    )


def assert_error(response, status, code):
    assert response.status_code == status, response.text

    body = response.json()

    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]


def assert_cache_empty(service, session):
    assert service.lesson_generator.get_cached_lesson(
        session["session_id"],
        session["contract"]["goal_version"],
        session["current_node_id"],
    ) is None


def test_get_lesson_success(api, session, mock_llm):
    client, _, _ = api

    response = client.get(
        lesson_url(session)
    )

    assert response.status_code == 200, response.text

    body = response.json()

    assert set(body) == {
        "node_id",
        "title",
        "explanation",
        "examples",
        "key_takeaways",
    }

    assert body["node_id"] == session["current_node_id"]
    assert body["title"] == "Generated lesson"
    assert len(mock_llm) == 1


def test_repeated_request_uses_cache(
    api, session, mock_llm
):
    client, _, _ = api

    first = client.get(lesson_url(session))
    second = client.get(lesson_url(session))

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
    assert len(mock_llm) == 1


def test_cache_isolated_between_sessions(
    api, session, mock_llm
):
    client, _, _ = api

    another = create_session(client)

    first = client.get(lesson_url(session))
    second = client.get(lesson_url(another))

    assert first.status_code == 200
    assert second.status_code == 200

    assert session["session_id"] != another["session_id"]
    assert len(mock_llm) == 2


def test_unknown_session(api, mock_llm):
    client, _, _ = api

    response = client.get(
        "/api/session/missing/nodes/repo/lesson"
    )

    assert_error(
        response,
        404,
        "SESSION_NOT_FOUND",
    )

    assert not mock_llm


def test_unknown_node(api, session, mock_llm):
    client, _, _ = api

    response = client.get(
        lesson_url(session, "missing-node")
    )

    assert_error(
        response,
        404,
        "NODE_NOT_FOUND",
    )

    assert not mock_llm


@pytest.mark.parametrize(
    "status",
    ["expired", "completed"],
)
def test_inactive_session(
    api, session, mock_llm, status
):
    client, _, store = api

    saved = store.get_session(
        session["session_id"]
    )

    saved.status = status

    if status == "expired":
        saved.deadline_at = NOW

    store.save_session(saved)

    response = client.get(
        lesson_url(session)
    )

    assert_error(
        response,
        409,
        "SESSION_NOT_ACTIVE",
    )

    assert not mock_llm


def test_skipped_node(api, session, mock_llm):
    client, _, store = api

    saved = store.get_session(
        session["session_id"]
    )

    node = next(
        node for node in saved.graph.nodes
        if node.node_id == session["current_node_id"]
    )

    node.status = "skipped"

    store.save_session(saved)

    response = client.get(
        lesson_url(session)
    )

    assert_error(
        response,
        409,
        "NODE_SKIPPED",
    )

    assert not mock_llm


def test_unmet_prerequisites(
    api, session, mock_llm
):
    client, _, store = api

    saved = store.get_session(
        session["session_id"]
    )

    locked_node = next(
        node for node in saved.graph.nodes
        if node.prerequisite_ids
    )

    response = client.get(
        lesson_url(session, locked_node.node_id)
    )

    assert_error(
        response,
        409,
        "PREREQUISITES_NOT_MET",
    )

    assert not mock_llm


def test_llm_failure_is_sanitized(
    api, session, monkeypatch
):
    client, service, _ = api

    async def fake_generate(**kwargs):
        raise LLMError(
            "provider_unavailable",
            "private-provider-detail",
        )

    monkeypatch.setattr(
        lesson_module,
        "generate_structured",
        fake_generate,
    )

    response = client.get(
        lesson_url(session)
    )

    assert_error(
        response,
        503,
        "LESSON_GENERATION_FAILED",
    )

    assert "private-provider-detail" not in response.text

    assert_cache_empty(service, session)


def test_failed_generation_can_retry(
    api, session, monkeypatch
):
    client, service, _ = api

    calls = []

    async def fake_generate(**kwargs):
        calls.append(kwargs)

        if len(calls) == 1:
            raise LLMError(
                "provider_unavailable",
                "Temporary failure",
            )

        return LessonContent(
            node_id=session["current_node_id"],
            title="Retry success",
            explanation="Explanation",
            examples=[],
            key_takeaways=["Takeaway"],
        )

    monkeypatch.setattr(
        lesson_module,
        "generate_structured",
        fake_generate,
    )

    first = client.get(
        lesson_url(session)
    )

    assert_error(
        first,
        503,
        "LESSON_GENERATION_FAILED",
    )

    assert_cache_empty(service, session)

    second = client.get(
        lesson_url(session)
    )

    assert second.status_code == 200
    assert second.json()["title"] == "Retry success"
    assert len(calls) == 2


@pytest.mark.parametrize(
    ("change", "expected_error"),
    [
        ("expire", "SESSION_NOT_ACTIVE"),
        ("goal_version", "STALE_GOAL_VERSION"),
        ("graph_version", "STALE_GRAPH_VERSION"),
        ("skip_node", "NODE_SKIPPED"),
    ],
)
def test_revalidates_after_generation(
    api,
    session,
    monkeypatch,
    change,
    expected_error,
):
    client, service, store = api

    async def fake_generate(**kwargs):
        latest = store.get_session(
            session["session_id"]
        )

        if change == "expire":
            latest.deadline_at = NOW

        elif change == "goal_version":
            latest.contract.goal_version += 1
            latest.graph.goal_version += 1

        elif change == "graph_version":
            latest.graph.graph_version += 1

        elif change == "skip_node":
            node = next(
                node for node in latest.graph.nodes
                if node.node_id == session["current_node_id"]
            )

            node.status = "skipped"
            latest.graph.graph_version += 1

        store.save_session(latest)

        return LessonContent(
            node_id=session["current_node_id"],
            title="Stale lesson",
            explanation="Explanation",
            examples=[],
            key_takeaways=["Takeaway"],
        )

    monkeypatch.setattr(
        lesson_module,
        "generate_structured",
        fake_generate,
    )

    response = client.get(
        lesson_url(session)
    )

    assert_error(
        response,
        409,
        expected_error,
    )

    assert_cache_empty(service, session)

    latest = store.get_session(
        session["session_id"]
    )

    assert service.lesson_generator.get_cached_lesson(
        latest.session_id,
        latest.contract.goal_version,
        session["current_node_id"],
    ) is None


def test_cache_survives_replan(
    api, session, mock_llm
):
    client, _, _ = api

    first = client.get(
        lesson_url(session)
    )

    assert first.status_code == 200

    replan = client.post(
        f"/api/session/{session['session_id']}/replan",
        json={
            "goal_version": session["contract"]["goal_version"],
            "graph_version": session["graph"]["graph_version"],
            "trigger": "time_shortage",
            "remaining_minutes": 21,
        },
    )

    assert replan.status_code == 200, replan.text

    body = replan.json()

    assert body["outcome"] == "replanned"

    updated = body["session"]

    assert updated["graph"]["graph_version"] == (
        session["graph"]["graph_version"] + 1
    )

    assert updated["contract"]["goal_version"] == (
        session["contract"]["goal_version"]
    )

    second = client.get(
        lesson_url(
            updated,
            session["current_node_id"],
        )
    )

    assert second.status_code == 200
    assert second.json() == first.json()
    assert len(mock_llm) == 1


def test_lesson_preserves_session_and_practice(
    api, session, mock_llm
):
    client, _, store = api

    session_id = session["session_id"]

    before_session = store.get_session(session_id)

    before_practice = store.get_practice_state(
        session_id
    )

    before_version = store.practice_state_versions[
        session_id
    ]

    before_records = dict(store.records)

    response = client.get(
        lesson_url(session)
    )

    assert response.status_code == 200

    assert store.get_session(session_id) == before_session

    assert store.get_practice_state(
        session_id
    ) == before_practice

    assert store.practice_state_versions[
        session_id
    ] == before_version

    assert store.records == before_records


def test_completed_node_can_be_reviewed(
    api, session, mock_llm
):
    client, _, _ = api

    node_id = session["current_node_id"]

    completed = client.post(
        f"/api/session/{session['session_id']}"
        f"/nodes/{node_id}/complete",
        json={
            "goal_version": session["contract"]["goal_version"],
            "graph_version": session["graph"]["graph_version"],
        },
    )

    assert completed.status_code == 200

    response = client.get(
        lesson_url(session, node_id)
    )

    assert response.status_code == 200
    assert response.json()["node_id"] == node_id
    assert len(mock_llm) == 1
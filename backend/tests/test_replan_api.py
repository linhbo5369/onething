import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.learning import router as learning_router
from app.learning.service import SessionService
from app.main import app
from app.schemas.discovery import ContractResponse
from app.store import InMemoryStore


FIXTURE_PATH = (
    Path(__file__).resolve().parents[2]
    / "fixtures"
    / "git_session.json"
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

    now = datetime(
        2026, 6, 1, 12, 0,
        tzinfo=timezone.utc,
    )

    monkeypatch.setattr(
        service,
        "_now",
        lambda: now,
    )

    monkeypatch.setattr(
        learning_router,
        "session_service",
        service,
    )

    with TestClient(app) as client:
        yield client, service


@pytest.fixture
def created_session(api):
    client, service = api

    response = client.post(
        "/api/session",
        json={
            "contract_id": "contract_git_001",
            "goal_version": 1,
        },
    )

    assert response.status_code == 201

    return response.json()


def make_payload(session, **overrides):
    payload = {
        "goal_version": session["contract"]["goal_version"],
        "graph_version": session["graph"]["graph_version"],
        "trigger": "manual",
    }

    payload.update(overrides)

    return payload


def replan_url(session):
    return (
        f"/api/session/{session['session_id']}/replan"
    )


def assert_error(response, status, code):
    assert response.status_code == status

    body = response.json()

    assert set(body) == {"error"}
    assert body["error"]["code"] == code

    assert isinstance(
        body["error"]["message"],
        str,
    )

    assert body["error"]["message"]


def assert_no_private_fields(value):
    private_fields = {
        "correct_option_id",
        "expected",
        "check_type",
        "initial_state",
    }

    if isinstance(value, dict):
        assert private_fields.isdisjoint(value)

        for nested in value.values():
            assert_no_private_fields(nested)

    elif isinstance(value, list):
        for nested in value:
            assert_no_private_fields(nested)


@pytest.mark.parametrize(
    ("minutes", "outcome", "skipped", "extra", "increment"),
    [
        (30, "unchanged", [], 0, 0),
        (25, "replanned", ["pr"], 0, 1),
        (21, "replanned", ["remote", "pr"], 0, 1),
        (20, "needs_negotiation", [], 1, 0),
    ],
)
def test_replan_api_budget_scenarios(
    api,
    created_session,
    minutes,
    outcome,
    skipped,
    extra,
    increment,
):
    client, service = api

    response = client.post(
        replan_url(created_session),
        json=make_payload(
            created_session,
            trigger="time_shortage",
            remaining_minutes=minutes,
        ),
    )

    assert response.status_code == 200

    body = response.json()
    updated = body["session"]

    assert body["outcome"] == outcome
    assert body["skipped_node_ids"] == skipped
    assert body["suggested_extra_minutes"] == extra
    assert body["reason"]

    assert updated["session_id"] == (
        created_session["session_id"]
    )

    assert updated["graph"]["graph_version"] == (
        created_session["graph"]["graph_version"]
        + increment
    )

    assert updated["current_node_id"] == "repo"

    assert updated["contract"] == (
        created_session["contract"]
    )

    assert updated["challenge"] == (
        created_session["challenge"]
    )

    assert updated["deadline_at"] == (
        created_session["deadline_at"]
    )

    assert updated["remaining_seconds"] == 1800

    assert_no_private_fields(body)

    fetched = client.get(
        f"/api/session/{updated['session_id']}"
    )

    assert fetched.status_code == 200
    assert fetched.json() == updated


def test_replan_api_unknown_session(
    api, created_session
):
    client, _ = api

    response = client.post(
        "/api/session/missing/replan",
        json=make_payload(created_session),
    )

    assert_error(
        response,
        404,
        "SESSION_NOT_FOUND",
    )


@pytest.mark.parametrize(
    ("field", "code"),
    [
        ("goal_version", "STALE_GOAL_VERSION"),
        ("graph_version", "STALE_GRAPH_VERSION"),
    ],
)
def test_replan_api_stale_versions(
    api, created_session, field, code
):
    client, _ = api

    payload = make_payload(created_session)
    payload[field] += 1

    response = client.post(
        replan_url(created_session),
        json=payload,
    )

    assert_error(response, 409, code)


@pytest.mark.parametrize(
    "status",
    ["expired", "completed"],
)
def test_replan_api_inactive_session(
    api, created_session, status
):
    client, service = api

    session = service.store.get_session(
        created_session["session_id"]
    )

    if status == "expired":
        session.deadline_at = service._now()
    else:
        session.status = "completed"

    service.store.save_session(session)

    response = client.post(
        replan_url(created_session),
        json=make_payload(created_session),
    )

    assert_error(
        response,
        409,
        "SESSION_NOT_ACTIVE",
    )


def test_replan_api_unknown_node(
    api, created_session
):
    client, _ = api

    response = client.post(
        replan_url(created_session),
        json=make_payload(
            created_session,
            node_id="missing",
        ),
    )

    assert_error(
        response,
        404,
        "NODE_NOT_FOUND",
    )


def test_replan_api_mastery_requires_node(
    api, created_session
):
    client, _ = api

    response = client.post(
        replan_url(created_session),
        json=make_payload(
            created_session,
            trigger="mastery_update",
            mastery_estimate=0.8,
        ),
    )

    assert_error(
        response,
        422,
        "NODE_ID_REQUIRED",
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"goal_version": 0},
        {"graph_version": 0},
        {"trigger": "invalid"},
        {"remaining_minutes": -1},
        {"mastery_estimate": -0.1},
        {"mastery_estimate": 1.1},
    ],
)
def test_replan_api_invalid_payload(
    api, created_session, overrides
):
    client, _ = api

    response = client.post(
        replan_url(created_session),
        json=make_payload(
            created_session,
            **overrides,
        ),
    )

    assert_error(
        response,
        422,
        "VALIDATION_ERROR",
    )


def test_replan_api_missing_required_field(
    api, created_session
):
    client, _ = api

    payload = make_payload(created_session)
    del payload["graph_version"]

    response = client.post(
        replan_url(created_session),
        json=payload,
    )

    assert_error(
        response,
        422,
        "VALIDATION_ERROR",
    )


def test_replan_api_cannot_inflate_remaining_time(
    api, created_session
):
    client, service = api

    session = service.store.get_session(
        created_session["session_id"]
    )

    session.deadline_at = (
        service._now() + timedelta(minutes=20)
    )

    service.store.save_session(session)

    response = client.post(
        replan_url(created_session),
        json=make_payload(
            created_session,
            remaining_minutes=90,
        ),
    )

    assert response.status_code == 200

    body = response.json()

    assert body["outcome"] == "needs_negotiation"
    assert body["suggested_extra_minutes"] == 1
    assert body["session"]["remaining_seconds"] == 1200

    assert body["session"]["graph"] == (
        created_session["graph"]
    )


def test_replan_api_rejects_stale_request_replay(
    api, created_session
):
    client, _ = api

    payload = make_payload(
        created_session,
        remaining_minutes=25,
    )

    first = client.post(
        replan_url(created_session),
        json=payload,
    )

    assert first.status_code == 200
    assert first.json()["outcome"] == "replanned"

    second = client.post(
        replan_url(created_session),
        json=payload,
    )

    assert_error(
        second,
        409,
        "STALE_GRAPH_VERSION",
    )


def test_replan_api_mastery_update(
    api, created_session
):
    client, _ = api

    original = next(
        node
        for node in created_session["graph"]["nodes"]
        if node["node_id"] == "repo"
    )

    new_mastery = (
        0.9
        if original["mastery_estimate"] != 0.9
        else 0.8
    )

    response = client.post(
        replan_url(created_session),
        json=make_payload(
            created_session,
            trigger="mastery_update",
            node_id="repo",
            mastery_estimate=new_mastery,
        ),
    )

    assert response.status_code == 200

    body = response.json()

    assert body["outcome"] == "replanned"

    updated = next(
        node
        for node in body["session"]["graph"]["nodes"]
        if node["node_id"] == "repo"
    )

    assert updated["mastery_estimate"] == new_mastery

    assert body["session"]["graph"]["graph_version"] == (
        created_session["graph"]["graph_version"] + 1
    )


def test_replan_api_hides_mcq_answer_and_private_data(api):
    client, service = api

    data = service.store.get_contract(
        "contract_git_001"
    ).model_dump(mode="json")

    criteria = [
        {
            "criterion_id": "answer",
            "description": "Select the answer.",
            "required": True,
            "check_type": "mcq_correct",
            "expected": {
                "answer": "PRIVATE_ANSWER_SENTINEL"
            },
        }
    ]

    data["challenge"] = {
        "challenge_id": "synthetic_mcq",
        "type": "mcq",
        "title": "Synthetic MCQ",
        "instructions": "Choose the best answer.",
        "initial_state": {
            "private_seed": "PRIVATE_STATE_SENTINEL"
        },
        "mcq": {
            "question": "Which option is correct?",
            "options": [
                {
                    "option_id": "a",
                    "text": "First option",
                },
                {
                    "option_id": "b",
                    "text": "Second option",
                },
            ],
            "correct_option_id": "b",
        },
        "success_criteria": criteria,
    }

    data["contract"]["challenge_id"] = "synthetic_mcq"
    data["contract"]["success_criteria"] = criteria

    service.store.save_contract(
        ContractResponse.model_validate(data)
    )

    created = client.post(
        "/api/session",
        json={
            "contract_id": "contract_git_001",
            "goal_version": 1,
        },
    )

    assert created.status_code == 201

    session = created.json()

    response = client.post(
        replan_url(session),
        json=make_payload(
            session,
            remaining_minutes=25,
        ),
    )

    assert response.status_code == 200

    body = response.json()

    assert body["outcome"] == "replanned"

    assert_no_private_fields(body)

    assert "PRIVATE_ANSWER_SENTINEL" not in response.text
    assert "PRIVATE_STATE_SENTINEL" not in response.text

    mcq = body["session"]["challenge"]["mcq"]

    assert mcq["question"] == "Which option is correct?"
    assert len(mcq["options"]) == 2

    assert {
        option["option_id"]
        for option in mcq["options"]
    } == {"a", "b"}
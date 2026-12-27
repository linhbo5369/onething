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
    ReplanRequest,
)
from app.store import InMemoryStore


FIXTURE_PATH = (
    Path(__file__).resolve().parents[2]
    / "fixtures"
    / "git_session.json"
)


@pytest.fixture
def store():
    return InMemoryStore()


@pytest.fixture
def service(store, monkeypatch):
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

    return service


@pytest.fixture
def session(service):
    return service.create_session(
        CreateSessionRequest(
            contract_id="contract_git_001",
            goal_version=1,
        )
    )


def make_request(session, **overrides):
    data = {
        "goal_version": session.contract.goal_version,
        "graph_version": session.graph.graph_version,
        "trigger": "manual",
    }

    data.update(overrides)

    return ReplanRequest(**data)


def get_node(session, node_id):
    return next(
        node
        for node in session.graph.nodes
        if node.node_id == node_id
    )


def test_replan_rejects_unknown_session(service, session):
    with pytest.raises(SessionError) as error:
        service.replan_session(
            "missing",
            make_request(session),
        )

    assert error.value.code == "SESSION_NOT_FOUND"
    assert error.value.status_code == 404


@pytest.mark.parametrize(
    "status",
    ["expired", "completed"],
)
def test_replan_rejects_inactive_session(
    service, store, session, status
):
    if status == "expired":
        session.deadline_at = service._now()
    else:
        session.status = "completed"

    store.save_session(session)

    with pytest.raises(SessionError) as error:
        service.replan_session(
            session.session_id,
            make_request(session),
        )

    assert error.value.code == "SESSION_NOT_ACTIVE"
    assert error.value.status_code == 409

    assert store.get_session(
        session.session_id
    ).status == status


@pytest.mark.parametrize(
    ("field", "expected_code"),
    [
        ("goal_version", "STALE_GOAL_VERSION"),
        ("graph_version", "STALE_GRAPH_VERSION"),
    ],
)
def test_replan_rejects_stale_versions(
    service, store, session, field, expected_code
):
    original = session.model_copy(deep=True)

    request = make_request(session)

    setattr(
        request,
        field,
        getattr(request, field) + 1,
    )

    with pytest.raises(SessionError) as error:
        service.replan_session(
            session.session_id,
            request,
        )

    assert error.value.code == expected_code
    assert error.value.status_code == 409

    assert store.get_session(
        session.session_id
    ) == original


def test_replan_rejects_unknown_node(service, session):
    with pytest.raises(SessionError) as error:
        service.replan_session(
            session.session_id,
            make_request(
                session,
                node_id="missing",
            ),
        )

    assert error.value.code == "NODE_NOT_FOUND"
    assert error.value.status_code == 404


def test_replan_requires_node_for_mastery_update(
    service, session
):
    with pytest.raises(SessionError) as error:
        service.replan_session(
            session.session_id,
            make_request(
                session,
                trigger="mastery_update",
                mastery_estimate=0.8,
            ),
        )

    assert error.value.code == "NODE_ID_REQUIRED"
    assert error.value.status_code == 422


@pytest.mark.parametrize(
    ("minutes", "outcome", "skipped", "extra", "increment"),
    [
        (30, "unchanged", [], 0, 0),
        (25, "replanned", ["pr"], 0, 1),
        (21, "replanned", ["remote", "pr"], 0, 1),
        (20, "needs_negotiation", [], 1, 0),
        (15, "needs_negotiation", [], 6, 0),
        (5, "needs_negotiation", [], 16, 0),
    ],
)
def test_replan_budget_scenarios(
    service,
    store,
    session,
    minutes,
    outcome,
    skipped,
    extra,
    increment,
):
    response = service.replan_session(
        session.session_id,
        make_request(
            session,
            trigger="time_shortage",
            remaining_minutes=minutes,
        ),
    )

    assert response.outcome == outcome
    assert response.skipped_node_ids == skipped
    assert response.suggested_extra_minutes == extra

    assert response.session.graph.graph_version == (
        session.graph.graph_version + increment
    )

    assert response.session.current_node_id == "repo"

    assert response.session.contract == session.contract
    assert response.session.challenge == session.challenge
    assert response.session.deadline_at == session.deadline_at
    assert response.session.remaining_seconds == 1800

    assert store.get_session(
        session.session_id
    ) == response.session

    if outcome == "needs_negotiation":
        assert response.session.graph == session.graph


def test_replan_uses_server_remaining_time(
    service, store, session
):
    session.deadline_at = (
        service._now() + timedelta(minutes=25)
    )

    store.save_session(session)

    response = service.replan_session(
        session.session_id,
        make_request(session),
    )

    assert response.outcome == "replanned"
    assert response.skipped_node_ids == ["pr"]
    assert response.session.remaining_seconds == 1500


def test_replan_client_cannot_increase_time(
    service, store, session
):
    session.deadline_at = (
        service._now() + timedelta(minutes=20)
    )

    store.save_session(session)

    response = service.replan_session(
        session.session_id,
        make_request(
            session,
            remaining_minutes=90,
        ),
    )

    assert response.outcome == "needs_negotiation"
    assert response.suggested_extra_minutes == 1
    assert response.session.remaining_seconds == 1200
    assert response.session.deadline_at == session.deadline_at
    assert response.session.graph == session.graph


def test_difficulty_mastery_change_without_path_change_explains_update(
    service, session
):
    response = service.replan_session(
        session.session_id,
        make_request(
            session,
            trigger="difficulty",
            node_id="repo",
            mastery_estimate=0.4,
        ),
    )

    assert response.outcome == "replanned"
    assert response.reason == (
        "Your difficulty feedback updated the mastery estimate; "
        "the existing learning path remains suitable."
    )
    assert get_node(response.session, "repo").mastery_estimate == 0.4
    assert response.session.graph.graph_version == session.graph.graph_version + 1


def test_difficulty_without_graph_change_explains_unchanged_path(
    service, session
):
    response = service.replan_session(
        session.session_id,
        make_request(session, trigger="difficulty"),
    )

    assert response.outcome == "unchanged"
    assert response.reason == (
        "The existing learning path remains suitable under the "
        "current priorities and time budget."
    )
    assert response.session.graph.graph_version == session.graph.graph_version


def test_difficulty_path_change_explains_adjustment(
    service, session
):
    response = service.replan_session(
        session.session_id,
        make_request(
            session,
            trigger="difficulty",
            remaining_minutes=25,
        ),
    )

    assert response.outcome == "replanned"
    assert response.skipped_node_ids == ["pr"]
    assert response.reason == (
        "The learning path was adjusted under the current priorities "
        "and time budget."
    )
    assert response.session.graph.graph_version == session.graph.graph_version + 1


def test_difficulty_infeasible_does_not_persist_mastery_or_graph(
    service, store, session
):
    original = session.model_copy(deep=True)
    response = service.replan_session(
        session.session_id,
        make_request(
            session,
            trigger="difficulty",
            node_id="repo",
            mastery_estimate=0.4,
            remaining_minutes=20,
        ),
    )

    assert response.outcome == "needs_negotiation"
    assert response.reason == (
        "The required learning and assessment cannot fit in the "
        "remaining time. Add 1 minute to continue."
    )
    assert response.suggested_extra_minutes == 1
    assert response.session == original
    assert store.get_session(session.session_id) == original


def test_replan_mastery_only_increments_version(
    service, store, session
):
    original_node = get_node(session, "repo")

    new_mastery = (
        0.9
        if original_node.mastery_estimate != 0.9
        else 0.8
    )

    response = service.replan_session(
        session.session_id,
        make_request(
            session,
            trigger="mastery_update",
            node_id="repo",
            mastery_estimate=new_mastery,
        ),
    )

    assert response.outcome == "replanned"

    assert get_node(
        response.session, "repo"
    ).mastery_estimate == new_mastery

    assert response.session.graph.graph_version == (
        session.graph.graph_version + 1
    )

    assert [
        node.status
        for node in response.session.graph.nodes
    ] == [
        node.status
        for node in session.graph.nodes
    ]

    assert store.get_session(
        session.session_id
    ) == response.session


def test_replan_mastery_and_status_change_increment_once(
    service, session
):
    original_mastery = get_node(
        session, "repo"
    ).mastery_estimate

    new_mastery = (
        0.9 if original_mastery != 0.9 else 0.8
    )

    response = service.replan_session(
        session.session_id,
        make_request(
            session,
            trigger="mastery_update",
            node_id="repo",
            mastery_estimate=new_mastery,
            remaining_minutes=21,
        ),
    )

    assert response.outcome == "replanned"

    assert response.skipped_node_ids == [
        "remote", "pr"
    ]

    assert get_node(
        response.session, "repo"
    ).mastery_estimate == new_mastery

    assert response.session.graph.graph_version == (
        session.graph.graph_version + 1
    )


def test_replan_infeasible_mastery_update_is_not_saved(
    service, store, session
):
    original = session.model_copy(deep=True)

    original_mastery = get_node(
        session, "repo"
    ).mastery_estimate

    new_mastery = (
        0.9 if original_mastery != 0.9 else 0.8
    )

    response = service.replan_session(
        session.session_id,
        make_request(
            session,
            trigger="mastery_update",
            node_id="repo",
            mastery_estimate=new_mastery,
            remaining_minutes=20,
        ),
    )

    assert response.outcome == "needs_negotiation"
    assert response.suggested_extra_minutes == 1
    assert response.session == original

    assert store.get_session(
        session.session_id
    ) == original


def test_replan_repeated_request_is_idempotent(
    service, session
):
    first = service.replan_session(
        session.session_id,
        make_request(
            session,
            remaining_minutes=25,
        ),
    )

    second = service.replan_session(
        session.session_id,
        make_request(
            first.session,
            remaining_minutes=25,
        ),
    )

    assert first.outcome == "replanned"
    assert second.outcome == "unchanged"
    assert second.session == first.session
    assert second.skipped_node_ids == ["pr"]


def test_replan_rejects_old_version_after_change(
    service, session
):
    request = make_request(
        session,
        remaining_minutes=25,
    )

    first = service.replan_session(
        session.session_id,
        request,
    )

    assert first.outcome == "replanned"

    with pytest.raises(SessionError) as error:
        service.replan_session(
            session.session_id,
            request,
        )

    assert error.value.code == "STALE_GRAPH_VERSION"
    assert error.value.status_code == 409


def test_replan_after_extension_restores_skipped_nodes(
    service, store, session
):
    session.deadline_at = (
        service._now() + timedelta(minutes=25)
    )

    store.save_session(session)

    first = service.replan_session(
        session.session_id,
        make_request(session),
    )

    assert first.skipped_node_ids == ["pr"]

    extended = service.extend_session(
        session.session_id,
        ExtendRequest(
            goal_version=session.contract.goal_version,
            extra_minutes=5,
        ),
    )

    assert extended.remaining_seconds == 1800
    assert extended.graph == first.session.graph

    restored = service.replan_session(
        session.session_id,
        make_request(extended),
    )

    assert restored.outcome == "replanned"
    assert restored.skipped_node_ids == []

    assert get_node(
        restored.session, "pr"
    ).status == "pending"

    assert restored.session.graph.graph_version == (
        first.session.graph.graph_version + 1
    )


def test_replan_preserves_progress_practice_and_evidence(
    service, store, session
):
    completed = service.complete_node(
        session.session_id,
        "repo",
        CompleteNodeRequest(
            goal_version=session.contract.goal_version,
            graph_version=session.graph.graph_version,
            mastery_estimate=0.9,
        ),
    )

    get_node(
        completed, "repo"
    ).evidence_ids.append("node-evidence-001")

    completed.evidence_ids.append(
        "session-evidence-001"
    )

    store.save_session(completed)

    practice = store.get_practice_state(
        session.session_id
    )

    practice["staged_files"].append("README.md")

    store.save_practice_state(
        session.session_id,
        practice,
    )

    original = completed.model_copy(deep=True)

    response = service.replan_session(
        session.session_id,
        make_request(
            completed,
            remaining_minutes=19,
        ),
    )

    assert response.outcome == "replanned"

    assert response.skipped_node_ids == [
        "remote", "pr"
    ]

    assert get_node(
        response.session, "repo"
    ) == get_node(original, "repo")

    assert response.session.current_node_id == "branch"
    assert response.session.evidence_ids == original.evidence_ids
    assert response.session.contract == original.contract
    assert response.session.challenge == original.challenge
    assert response.session.source == original.source
    assert response.session.started_at == original.started_at
    assert response.session.deadline_at == original.deadline_at

    assert store.get_practice_state(
        session.session_id
    ) == practice

    assert store.get_session(
        session.session_id
    ) == response.session

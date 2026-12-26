import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.evidence import router as evidence_router
from app.learning import router as learning_router
from app.learning.service import SessionService
from app.main import app
from app.schemas.discovery import ContractResponse
from app.store import InMemoryStore


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "fixtures" / "git_session.json"
NOW = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
EXPECTED = {
    "conflict_status": 409,
    "passed_proof": "passed",
    "reactivated_status": "active",
}


class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW


@pytest.fixture
def evidence_api(monkeypatch):
    fixture_data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    contract_data = ContractResponse.model_validate(fixture_data)
    isolated_store = InMemoryStore()
    isolated_store.save_contract(contract_data)

    service = SessionService(isolated_store)
    monkeypatch.setattr(service, "_now", lambda: NOW)
    monkeypatch.setattr(learning_router, "session_service", service)
    monkeypatch.setattr(evidence_router, "session_service", service)
    monkeypatch.setattr(evidence_router, "store", isolated_store)
    monkeypatch.setattr(evidence_router, "datetime", FrozenDateTime)

    with TestClient(app) as client:
        yield client, isolated_store, service, contract_data


def create_session(client, contract_data):
    response = client.post(
        "/api/session",
        json={
            "contract_id": contract_data.contract.contract_id,
            "goal_version": contract_data.contract.goal_version,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["session_id"]


def git_action(client, session):
    return client.post(
        f"/api/session/{session.session_id}/git/action",
        json={
            "goal_version": session.contract.goal_version,
            "challenge_id": session.challenge.challenge_id,
            "action": "create_branch",
            "arguments": {"branch_name": "blocked-branch"},
        },
    )


def assessment(client, session):
    return client.post(
        "/api/assessment",
        json={
            "session_id": session.session_id,
            "challenge_id": session.challenge.challenge_id,
            "goal_version": session.contract.goal_version,
        },
    )


def test_expired_session_rejects_git_and_assessment_without_evidence(evidence_api):
    client, isolated_store, _, contract_data = evidence_api
    session_id = create_session(client, contract_data)
    session = isolated_store.get_session(session_id)
    before_practice = isolated_store.get_practice_state(session_id)
    before_evidence_ids = list(session.evidence_ids)
    before_records = dict(isolated_store.records)

    session.deadline_at = NOW
    isolated_store.save_session(session)
    expired_session = isolated_store.get_session(session_id)

    git_response = git_action(client, expired_session)
    assessment_response = assessment(client, expired_session)

    assert git_response.status_code == EXPECTED["conflict_status"]
    assert git_response.json()["error"]["code"] == "SESSION_NOT_ACTIVE"
    assert assessment_response.status_code == EXPECTED["conflict_status"]
    assert assessment_response.json()["error"]["code"] == "SESSION_NOT_ACTIVE"
    assert isolated_store.get_session(session_id).status == "expired"
    assert isolated_store.get_practice_state(session_id) == before_practice
    assert isolated_store.get_session(session_id).evidence_ids == before_evidence_ids
    assert isolated_store.records == before_records


def test_completed_session_rejects_actions_but_keeps_proof_retrievable(evidence_api):
    client, isolated_store, _, contract_data = evidence_api
    session_id = create_session(client, contract_data)
    session = isolated_store.get_session(session_id)

    for action, arguments in (
        ("create_branch", {"branch_name": "feature/docs"}),
        ("switch_branch", {"branch_name": "feature/docs"}),
        ("stage", {"files": ["README.md"]}),
        ("commit", {"message": "Update README"}),
    ):
        response = client.post(
            f"/api/session/{session_id}/git/action",
            json={
                "goal_version": session.contract.goal_version,
                "challenge_id": session.challenge.challenge_id,
                "action": action,
                "arguments": arguments,
            },
        )
        assert response.status_code == 200, response.text

    passed_response = assessment(client, session)
    assert passed_response.status_code == 200, passed_response.text
    proof = passed_response.json()
    assert proof["status"] == EXPECTED["passed_proof"]
    practice_after_pass = isolated_store.get_practice_state(session_id)
    records_after_pass = dict(isolated_store.records)

    rejected_git = git_action(client, isolated_store.get_session(session_id))
    rejected_assessment = assessment(client, isolated_store.get_session(session_id))
    reopened = client.get(f"/api/record/{proof['record_id']}")

    assert rejected_git.status_code == 409
    assert rejected_git.json()["error"]["code"] == "SESSION_NOT_ACTIVE"
    assert rejected_assessment.status_code == 409
    assert rejected_assessment.json()["error"]["code"] == "SESSION_NOT_ACTIVE"
    assert isolated_store.get_session(session_id).status == "completed"
    assert isolated_store.get_practice_state(session_id) == practice_after_pass
    assert isolated_store.records == records_after_pass
    assert reopened.status_code == 200, reopened.text
    assert reopened.json() == proof


def test_extend_preserves_versioned_practice_and_records_then_allows_assessment(evidence_api):
    client, isolated_store, _, contract_data = evidence_api
    session_id = create_session(client, contract_data)
    session = isolated_store.get_session(session_id)

    for action, arguments in (
        ("create_branch", {"branch_name": "feature/docs"}),
        ("switch_branch", {"branch_name": "feature/docs"}),
    ):
        response = client.post(
            f"/api/session/{session_id}/git/action",
            json={
                "goal_version": session.contract.goal_version,
                "challenge_id": session.challenge.challenge_id,
                "action": action,
                "arguments": arguments,
            },
        )
        assert response.status_code == 200, response.text

    partial_response = assessment(client, session)
    assert partial_response.status_code == 200, partial_response.text
    prior_proof = partial_response.json()
    assert prior_proof["status"] == "partial"
    practice_before_extend = isolated_store.get_practice_state(session_id)
    version_before_extend = isolated_store.practice_state_versions[session_id]
    evidence_ids_before_extend = list(isolated_store.get_session(session_id).evidence_ids)
    records_before_extend = dict(isolated_store.records)

    expired = isolated_store.get_session(session_id)
    expired.deadline_at = NOW
    isolated_store.save_session(expired)
    extension = client.post(
        f"/api/session/{session_id}/extend",
        json={"goal_version": session.contract.goal_version, "extra_minutes": 5},
    )

    assert extension.status_code == 200, extension.text
    assert extension.json()["status"] == EXPECTED["reactivated_status"]
    assert isolated_store.get_practice_state(session_id) == practice_before_extend
    assert isolated_store.practice_state_versions[session_id] == version_before_extend
    assert isolated_store.get_session(session_id).evidence_ids == evidence_ids_before_extend
    assert isolated_store.records == records_before_extend
    reopened_prior_proof = client.get(f"/api/record/{prior_proof['record_id']}")
    assert reopened_prior_proof.status_code == 200, reopened_prior_proof.text
    assert reopened_prior_proof.json() == prior_proof

    for action, arguments in (
        ("stage", {"files": ["README.md"]}),
        ("commit", {"message": "Update README"}),
    ):
        response = client.post(
            f"/api/session/{session_id}/git/action",
            json={
                "goal_version": session.contract.goal_version,
                "challenge_id": session.challenge.challenge_id,
                "action": action,
                "arguments": arguments,
            },
        )
        assert response.status_code == 200, response.text

    continued_assessment = assessment(client, session)
    assert continued_assessment.status_code == 200, continued_assessment.text
    assert continued_assessment.json()["status"] == "passed"
    assert isolated_store.get_session(session_id).status == "completed"
    assert isolated_store.get_record(prior_proof["record_id"]) is not None


def test_replan_after_partial_assessment_preserves_evidence_and_completes(evidence_api):
    client, isolated_store, _, contract_data = evidence_api
    session_id = create_session(client, contract_data)
    session = isolated_store.get_session(session_id)

    for action, arguments in (
        ("create_branch", {"branch_name": "feature/docs"}),
        ("switch_branch", {"branch_name": "feature/docs"}),
    ):
        response = client.post(
            f"/api/session/{session_id}/git/action",
            json={
                "goal_version": session.contract.goal_version,
                "challenge_id": session.challenge.challenge_id,
                "action": action,
                "arguments": arguments,
            },
        )
        assert response.status_code == 200, response.text

    partial_response = assessment(client, session)
    assert partial_response.status_code == 200, partial_response.text
    prior_proof = partial_response.json()
    assert prior_proof["status"] == "partial"

    before_replan = isolated_store.get_session(session_id)
    practice_before_replan = isolated_store.get_practice_state(session_id)
    practice_version_before_replan = isolated_store.practice_state_versions[session_id]
    evidence_ids_before_replan = list(before_replan.evidence_ids)
    records_before_replan = {
        record_id: record.model_copy(deep=True)
        for record_id, record in isolated_store.records.items()
    }
    graph_version_before_replan = before_replan.graph.graph_version
    public_before_replan = client.get(f"/api/session/{session_id}")
    assert public_before_replan.status_code == 200, public_before_replan.text
    public_before_replan = public_before_replan.json()

    replan_response = client.post(
        f"/api/session/{session_id}/replan",
        json={
            "goal_version": before_replan.contract.goal_version,
            "graph_version": before_replan.graph.graph_version,
            "trigger": "time_shortage",
            "remaining_minutes": 21,
        },
    )
    assert replan_response.status_code == 200, replan_response.text
    replan_body = replan_response.json()
    replanned = replan_body["session"]

    assert replan_body["outcome"] == "replanned"
    assert replan_body["skipped_node_ids"] == ["remote", "pr"]

    node_statuses = {
        node["node_id"]: node["status"]
        for node in replanned["graph"]["nodes"]
    }

    assert node_statuses["remote"] == "skipped"
    assert node_statuses["pr"] == "skipped"

    for node_id in before_replan.contract.required_node_ids:
        assert node_statuses[node_id] != "skipped"

    assert replanned["graph"]["graph_version"] == graph_version_before_replan + 1
    assert replanned["contract"] == public_before_replan["contract"]
    assert replanned["challenge"] == public_before_replan["challenge"]
    assert replanned["evidence_ids"] == public_before_replan["evidence_ids"]
    assert replanned["deadline_at"] == public_before_replan["deadline_at"]

    private_fields = {"expected", "check_type", "correct_option_id", "initial_state"}

    def assert_no_private_fields(value):
        if isinstance(value, dict):
            assert private_fields.isdisjoint(value)
            for nested in value.values():
                assert_no_private_fields(nested)
        elif isinstance(value, list):
            for nested in value:
                assert_no_private_fields(nested)

    assert_no_private_fields(replan_body)

    after_replan = isolated_store.get_session(session_id)
    assert after_replan.contract.goal_version == before_replan.contract.goal_version
    assert after_replan.challenge == before_replan.challenge
    assert isolated_store.get_practice_state(session_id) == practice_before_replan
    assert isolated_store.practice_state_versions[session_id] == practice_version_before_replan
    assert after_replan.evidence_ids == evidence_ids_before_replan
    assert isolated_store.records == records_before_replan
    assert after_replan.deadline_at == before_replan.deadline_at

    proof_after_replan = client.get(
        f"/api/record/{prior_proof['record_id']}"
    )
    assert proof_after_replan.status_code == 200, proof_after_replan.text
    assert proof_after_replan.json() == prior_proof

    for action, arguments in (
        ("stage", {"files": ["README.md"]}),
        ("commit", {"message": "Update README"}),
    ):
        current_session = isolated_store.get_session(session_id)
        response = client.post(
            f"/api/session/{session_id}/git/action",
            json={
                "goal_version": current_session.contract.goal_version,
                "challenge_id": current_session.challenge.challenge_id,
                "action": action,
                "arguments": arguments,
            },
        )
        assert response.status_code == 200, response.text

    passed_response = assessment(client, isolated_store.get_session(session_id))
    assert passed_response.status_code == 200, passed_response.text
    assert passed_response.json()["status"] == "passed"
    assert isolated_store.get_session(session_id).status == "completed"

    reopened_prior_proof = client.get(f"/api/record/{prior_proof['record_id']}")
    assert reopened_prior_proof.status_code == 200, reopened_prior_proof.text
    assert reopened_prior_proof.json() == prior_proof

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.learning import LearningSession
from app.store import store


@pytest.fixture
def mcq_session():
    fixture_path = Path(__file__).resolve().parents[2] / "fixtures" / "git_session.json"
    data = json.loads(fixture_path.read_text(encoding="utf-8"))

    criterion = {
        "criterion_id": "fifo",
        "description": "Identify the data structure that follows FIFO.",
        "required": True,
        "check_type": "mcq_correct",
        "expected": {"answer": "Queue"},
    }
    challenge_id = "mcq_fifo"
    data["contract"].update(
        topic="Data structures",
        agreed_goal="Identify the data structure that follows FIFO.",
        challenge_id=challenge_id,
        success_criteria=[criterion],
    )

    now = datetime.now(timezone.utc)
    session = LearningSession(
        session_id="test_mcq_assessment",
        contract=data["contract"],
        graph=data["graph"],
        challenge={
            "challenge_id": challenge_id,
            "type": "mcq",
            "title": "FIFO",
            "instructions": "Select one answer.",
            "initial_state": {},
            "success_criteria": [criterion],
            "mcq": {
                "question": "Which data structure follows FIFO?",
                "options": [
                    {"option_id": "a", "text": "Stack"},
                    {"option_id": "b", "text": "Queue"},
                ],
                "correct_option_id": "b",
            },
        },
        source="fixture",
        started_at=now,
        deadline_at=now + timedelta(minutes=30),
        remaining_seconds=1800,
    )

    store.clear()
    try:
        store.save_session(session)
        yield session
    finally:
        store.clear()


def test_correct_mcq_persists_proof_and_links_evidence(mcq_session):
    with TestClient(app) as client:
        response = client.post(
            "/api/assessment",
            json={
                "session_id": mcq_session.session_id,
                "challenge_id": mcq_session.challenge.challenge_id,
                "goal_version": mcq_session.contract.goal_version,
                "selected_option_id": "b",
            },
        )

    assert response.status_code == 200, response.text

    proof = response.json()
    with TestClient(app) as reader:
        reopened = reader.get(f"/api/record/{proof['record_id']}")

    assert reopened.status_code == 200, reopened.text
    assert reopened.json() == proof
    assert proof["status"] == "passed"
    assert proof["session_id"] == mcq_session.session_id
    assert proof["challenge_id"] == mcq_session.challenge.challenge_id
    assert proof["goal_version"] == mcq_session.contract.goal_version

    assert len(proof["evidence"]) == 1
    evidence = proof["evidence"][0]
    assert evidence["criterion_id"] == "fifo"
    assert evidence["passed"] is True
    assert evidence["assisted"] is False

    saved_record = store.get_record(proof["record_id"])
    assert saved_record is not None
    assert saved_record.model_dump(mode="json") == proof

    saved_session = store.get_session(mcq_session.session_id)
    assert saved_session is not None
    assert saved_session.status == "completed"
    assert evidence["evidence_id"] in saved_session.evidence_ids

def test_wrong_mcq_option_saves_failed_evidence(mcq_session):
    with TestClient(app) as client:
        response = client.post(
            "/api/assessment",
            json={
                "session_id": mcq_session.session_id,
                "challenge_id": mcq_session.challenge.challenge_id,
                "goal_version": mcq_session.contract.goal_version,
                "selected_option_id": "a",
            },
        )

    assert response.status_code == 200, response.text
    proof = response.json()
    assert proof["status"] == "not_yet"
    assert len(proof["evidence"]) == 1

    evidence = proof["evidence"][0]
    assert evidence["criterion_id"] == "fifo"
    assert evidence["passed"] is False
    assert store.get_record(proof["record_id"]) is not None

    saved_session = store.get_session(mcq_session.session_id)
    assert saved_session is not None
    assert saved_session.status == "active"
    assert evidence["evidence_id"] in saved_session.evidence_ids


def test_unknown_mcq_option_leaves_store_unchanged(mcq_session):
    record_ids_before = set(store.records)
    evidence_ids_before = list(mcq_session.evidence_ids)

    with TestClient(app) as client:
        response = client.post(
            "/api/assessment",
            json={
                "session_id": mcq_session.session_id,
                "challenge_id": mcq_session.challenge.challenge_id,
                "goal_version": mcq_session.contract.goal_version,
                "selected_option_id": "z",
            },
        )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "invalid_selection"
    assert set(store.records) == record_ids_before

    saved_session = store.get_session(mcq_session.session_id)
    assert saved_session is not None
    assert saved_session.evidence_ids == evidence_ids_before

@pytest.mark.parametrize("submitted_from", ["old_goal", "old_challenge"])
def test_stale_assessment_returns_conflict_without_saving(mcq_session, submitted_from):
    previous_version = mcq_session.contract.goal_version
    mcq_session.contract.goal_version = previous_version + 1
    mcq_session.graph.goal_version = mcq_session.contract.goal_version
    store.save_session(mcq_session)

    payload = {
        "session_id": mcq_session.session_id,
        "challenge_id": mcq_session.challenge.challenge_id,
        "goal_version": mcq_session.contract.goal_version,
        "selected_option_id": "b",
    }
    if submitted_from == "old_goal":
        payload["goal_version"] = previous_version
    else:
        payload["challenge_id"] = "previous_mcq_challenge"

    records_before = set(store.records)
    evidence_ids_before = list(mcq_session.evidence_ids)

    with TestClient(app) as client:
        response = client.post("/api/assessment", json=payload)

    assert response.status_code == 409, response.text
    expected_code = (
        "STALE_GOAL_VERSION" if submitted_from == "old_goal" else "CHALLENGE_MISMATCH"
    )
    assert response.json()["error"]["code"] == expected_code
    assert set(store.records) == records_before

    saved_session = store.get_session(mcq_session.session_id)
    assert saved_session is not None
    assert saved_session.evidence_ids == evidence_ids_before

def test_get_unknown_proof_returns_not_found():
    with TestClient(app) as client:
        response = client.get("/api/record/nonexistent-proof")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "record_not_found"

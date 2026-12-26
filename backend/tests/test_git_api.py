import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.learning import LearningSession
from app.store import store


FIXTURE_PATH = Path(__file__).resolve().parents[2] / "fixtures" / "git_session.json"


@pytest.fixture
def git_sessions():
    data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    sessions = []
    store.clear()
    for session_id in ("git_api_a", "git_api_b"):
        sessions.append(LearningSession(
            session_id=session_id,
            contract=data["contract"],
            graph=data["graph"],
            challenge=data["challenge"],
            source="fixture",
            started_at=now,
            deadline_at=now + timedelta(minutes=30),
            remaining_seconds=1800,
        ))
        store.save_session(sessions[-1])
    try:
        yield sessions
    finally:
        store.clear()


def action(client, session, name, arguments=None, **overrides):
    payload = {
        "goal_version": session.contract.goal_version,
        "challenge_id": session.challenge.challenge_id,
        "action": name,
        "arguments": arguments or {},
    }
    payload.update(overrides)
    return client.post(f"/api/session/{session.session_id}/git/action", json=payload)


def test_status_initializes_and_returns_public_sandbox_state(git_sessions):
    session = git_sessions[0]
    with TestClient(app) as client:
        response = action(client, session, "status")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["accepted"] is True
    assert body["session_id"] == session.session_id
    assert body["state"]["current_branch"] == "main"
    assert body["state"]["staged_files"] == []
    assert "success_criteria" not in body["state"]
    assert store.get_practice_state(session.session_id) == session.challenge.initial_state


def test_supported_actions_persist_without_touching_other_sessions(git_sessions):
    session_a, session_b = git_sessions
    with TestClient(app) as client:
        assert action(client, session_a, "create_branch", {"branch_name": "feature/docs"}).json()["accepted"]
        assert action(client, session_a, "switch_branch", {"branch_name": "feature/docs"}).json()["accepted"]
        assert action(client, session_a, "stage", {"files": ["README.md", "notes.txt"]}).json()["accepted"]
        assert action(client, session_a, "unstage", {"files": ["notes.txt"]}).json()["accepted"]
        committed = action(client, session_a, "commit", {"message": "Update README"})
        untouched = action(client, session_b, "status")

    assert committed.status_code == 200
    state_a = committed.json()["state"]
    assert state_a["commits"][0]["files"] == ["README.md"]
    assert state_a["working_tree"]["notes.txt"] == "modified_unstaged"
    assert untouched.json()["state"]["current_branch"] == "main"
    assert untouched.json()["state"]["staged_files"] == []


def test_reset_restores_initial_state(git_sessions):
    session = git_sessions[0]
    with TestClient(app) as client:
        action(client, session, "create_branch", {"branch_name": "feature/docs"})
        response = action(client, session, "reset")

    assert response.status_code == 200, response.text
    assert response.json()["state"] == session.challenge.initial_state
    assert store.get_practice_state(session.session_id) == session.challenge.initial_state


def test_new_goal_version_starts_a_fresh_sandbox(git_sessions):
    session = git_sessions[0]
    with TestClient(app) as client:
        action(client, session, "create_branch", {"branch_name": "feature/docs"})
        revised = session.model_copy(
            update={
                "contract": session.contract.model_copy(
                    update={"goal_version": session.contract.goal_version + 1}
                )
            },
            deep=True,
        )
        store.save_session(revised)
        response = action(client, revised, "status")

    assert response.status_code == 200, response.text
    assert response.json()["state"] == session.challenge.initial_state
    assert store.get_practice_state(session.session_id) == session.challenge.initial_state


def test_commit_action_records_all_submitted_files(git_sessions):
    session = git_sessions[0]
    with TestClient(app) as client:
        staged = action(client, session, "stage", {"files": ["README.md", "notes.txt"]})
        committed = action(client, session, "commit", {"message": "Commit both files"})

    assert staged.status_code == 200
    assert committed.status_code == 200, committed.text
    assert committed.json()["state"]["commits"][0]["files"] == ["README.md", "notes.txt"]


@pytest.mark.parametrize("action_name,arguments", [
    ("create_branch", {"branch_name": "main"}),
    ("switch_branch", {"branch_name": "missing"}),
    ("stage", {"files": ["README.md", "missing.txt"]}),
    ("unstage", {"files": ["notes.txt"]}),
    ("commit", {"message": "empty"}),
    ("commit", {"message": "  "}),
    ("stage", {"files": "README.md"}),
    ("status", {"unexpected": True}),
])
def test_invalid_actions_do_not_save_changes(git_sessions, action_name, arguments):
    session = git_sessions[0]
    initial = session.challenge.initial_state
    with TestClient(app) as client:
        action(client, session, "status")
        before = store.get_practice_state(session.session_id)
        response = action(client, session, action_name, arguments)

    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "invalid_action"
    assert store.get_practice_state(session.session_id) == before
    assert initial == session.challenge.initial_state


def test_stale_goal_or_challenge_is_rejected_without_mutation(git_sessions):
    session = git_sessions[0]
    with TestClient(app) as client:
        action(client, session, "status")
        before = store.get_practice_state(session.session_id)
        stale_version = action(
            client,
            session,
            "create_branch",
            {"branch_name": "stale"},
            goal_version=session.contract.goal_version + 1,
        )
        stale_challenge = action(client, session, "create_branch", {"branch_name": "stale"}, challenge_id="old-challenge")

    assert stale_version.status_code == 409
    assert stale_version.json()["error"]["code"] == "STALE_GOAL_VERSION"
    assert stale_challenge.status_code == 409
    assert stale_challenge.json()["error"]["code"] == "CHALLENGE_MISMATCH"
    assert store.get_practice_state(session.session_id) == before


def assess(client, session, **overrides):
    payload = {
        "session_id": session.session_id,
        "challenge_id": session.challenge.challenge_id,
        "goal_version": session.contract.goal_version,
    }
    payload.update(overrides)
    return client.post("/api/assessment", json=payload)


def complete_selective_commit(client, session, files):
    action(client, session, "create_branch", {"branch_name": "feature/docs"})
    action(client, session, "switch_branch", {"branch_name": "feature/docs"})
    action(client, session, "stage", {"files": files})
    return action(client, session, "commit", {"message": "Update selected files"})


def test_git_assessment_grades_saved_selective_commit_and_persists_private_safe_proof(git_sessions):
    session = git_sessions[0]
    with TestClient(app) as client:
        complete_selective_commit(client, session, ["README.md"])
        response = assess(client, session, answer="fake client result", selected_option_id="correct")

    assert response.status_code == 200, response.text
    proof = response.json()
    assert proof["status"] == "passed"
    assert {item["criterion_id"]: item["passed"] for item in proof["evidence"]} == {
        "correct_branch": True,
        "readme_committed": True,
        "notes_preserved": True,
    }
    assert "expected" not in response.text
    assert "success_criteria" not in response.text
    assert store.get_record(proof["record_id"]).model_dump(mode="json") == proof
    saved_session = store.get_session(session.session_id)
    assert saved_session is not None
    assert saved_session.status == "completed"
    assert {item["evidence_id"] for item in proof["evidence"]}.issubset(saved_session.evidence_ids)


def test_git_assessment_reports_incorrect_commit_from_saved_state(git_sessions):
    session = git_sessions[0]
    with TestClient(app) as client:
        complete_selective_commit(client, session, ["README.md", "notes.txt"])
        response = assess(client, session)

    assert response.status_code == 200, response.text
    proof = response.json()
    assert proof["status"] == "partial"
    outcomes = {item["criterion_id"]: item["passed"] for item in proof["evidence"]}
    assert outcomes == {
        "correct_branch": True,
        "readme_committed": False,
        "notes_preserved": False,
    }

    saved_session = store.get_session(session.session_id)
    assert saved_session is not None
    assert saved_session.status == "active"


def test_git_assessment_rejects_stale_goal_without_saving(git_sessions):
    session = git_sessions[0]
    records_before = set(store.records)
    evidence_before = list(session.evidence_ids)
    with TestClient(app) as client:
        response = assess(client, session, goal_version=session.contract.goal_version + 1)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "STALE_GOAL_VERSION"
    assert set(store.records) == records_before
    assert store.get_session(session.session_id).evidence_ids == evidence_before
    assert store.get_practice_state(session.session_id) is None

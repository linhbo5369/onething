from fastapi.testclient import TestClient

from app.main import app
from app.store import store


def test_git_demo_disabled(monkeypatch):
    monkeypatch.setenv("DEMO_ACCESS_ENABLED", "false")

    with TestClient(app) as client:
        response = client.get("/api/demo/git")

    assert response.status_code == 404


def test_git_demo_creates_independent_sessions(monkeypatch):
    monkeypatch.setenv("DEMO_ACCESS_ENABLED", "true")

    with TestClient(app) as client:
        first = client.get(
            "/api/demo/git",
            follow_redirects=False,
        )
        second = client.get(
            "/api/demo/git",
            follow_redirects=False,
        )

        assert first.status_code == 303
        assert second.status_code == 303

        first_id = first.headers["location"].split("=")[1]
        second_id = second.headers["location"].split("=")[1]

        assert first_id != second_id

        for session_id in (first_id, second_id):
            session = store.get_session(session_id)

            assert session is not None
            assert session.source == "fixture"
            assert session.challenge.type == "git"

            response = client.get(
                f"/api/session/{session_id}"
            )

            assert response.status_code == 200

            action = client.post(
                f"/api/session/{session_id}/git/action",
                json={
                    "goal_version": 1,
                    "challenge_id": "git_selective_commit",
                    "action": "status",
                    "arguments": {},
                },
            )

            assert action.status_code == 200
            assert action.json()["state"]["current_branch"] == "main"
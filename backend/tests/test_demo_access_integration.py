import importlib.util
from datetime import datetime, timezone
from pathlib import Path

import dotenv
import pytest
from fastapi.testclient import TestClient

from app.evidence import router as evidence_router
from app.schemas.evidence import Evidence, ProofOfLearning
from app.security import budget


AUTH = ("demo-user", "test-password")


def load_app(monkeypatch, *, enabled=True):
    monkeypatch.setattr(
        dotenv,
        "load_dotenv",
        lambda *args, **kwargs: False,
    )

    monkeypatch.setattr(
        budget,
        "load_dotenv",
        lambda *args, **kwargs: False,
    )

    settings = {
        "DEPLOYMENT_SECURITY_ENABLED": "true",
        "LLM_RATE_LIMIT_REQUESTS": "2",
        "LLM_RATE_LIMIT_WINDOW_SECONDS": "60",
        "LLM_MAX_CONCURRENT_REQUESTS": "2",
        "LLM_GLOBAL_REQUEST_BUDGET": "5",
        "DEMO_ACCESS_ENABLED": (
            "true" if enabled else "false"
        ),
        "DEMO_ACCESS_USERNAME": AUTH[0],
        "DEMO_ACCESS_PASSWORD": AUTH[1],
    }

    for key, value in settings.items():
        monkeypatch.setenv(key, value)

    return import_main()


def import_main():
    main_path = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "main.py"
    )

    spec = importlib.util.spec_from_file_location(
        "demo_access_main_under_test",
        main_path,
    )

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module.app


def test_gate_runs_before_rate_limiter(monkeypatch):
    app = load_app(monkeypatch)

    with TestClient(app) as client:
        for _ in range(5):
            response = client.post(
                "/api/discover",
                json={},
            )

            assert response.status_code == 401

        response = client.post(
            "/api/discover",
            json={},
            auth=("wrong-user", "wrong-password"),
        )

        assert response.status_code == 401

        for _ in range(2):
            response = client.post(
                "/api/discover",
                json={},
                auth=AUTH,
            )

            assert response.status_code == 422

        limited = client.post(
            "/api/discover",
            json={},
            auth=AUTH,
        )

        assert limited.status_code == 429

        assert limited.json()["error"]["code"] == (
            "RATE_LIMIT_EXCEEDED"
        )

        assert int(limited.headers["Retry-After"]) > 0

        unauthorized = client.post(
            "/api/discover",
            json={},
        )

        assert unauthorized.status_code == 401

        assert client.get("/health").status_code == 200


def test_health_remains_public(monkeypatch):
    app = load_app(monkeypatch)

    with TestClient(app) as client:
        response = client.get("/health")

        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

        assert client.get("/docs").status_code == 401

        assert client.get(
            "/docs",
            auth=AUTH,
        ).status_code == 200


def test_disabled_gate_preserves_local_access(monkeypatch):
    app = load_app(monkeypatch, enabled=False)

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200

        assert client.get("/openapi.json").status_code == 200

        assert client.post(
            "/api/discover",
            json={},
        ).status_code == 422


def test_invalid_gate_configuration_fails_startup(
    monkeypatch,
):
    load_app(monkeypatch)

    monkeypatch.setenv("DEMO_ACCESS_PASSWORD", "")

    with pytest.raises(
        ValueError,
        match="DEMO_ACCESS_PASSWORD",
    ):
        import_main()


def test_proof_remains_shareable_and_read_only(monkeypatch):
    app = load_app(monkeypatch)

    now = datetime.now(timezone.utc)

    proof = ProofOfLearning(
        record_id="shared-record",
        session_id="original-session",
        challenge_id="mcq-fifo",
        goal_version=1,
        agreed_goal="Identify FIFO behavior.",
        status="passed",
        created_at=now,
        evidence=[
            Evidence(
                evidence_id="evidence-1",
                session_id="original-session",
                challenge_id="mcq-fifo",
                goal_version=1,
                criterion_id="fifo",
                passed=True,
                feedback="Correct selection.",
                assisted=False,
                created_at=now,
            )
        ],
    )

    record_reads = []

    def get_record(record_id):
        record_reads.append(record_id)

        if record_id == proof.record_id:
            return proof

        return None

    monkeypatch.setattr(
        evidence_router.store,
        "get_record",
        get_record,
    )

    before = proof.model_dump(mode="json")

    path = "/api/record/shared-record"

    with TestClient(app) as client:
        unauthorized = client.get(path)

        assert unauthorized.status_code == 401
        assert record_reads == []

        first = client.get(path, auth=AUTH)

        assert first.status_code == 200
        assert first.json() == before

        with TestClient(app) as another_client:
            shared = another_client.get(
                path,
                auth=AUTH,
            )

            assert shared.status_code == 200
            assert shared.json() == first.json()

        rejected_write = client.post(
            path,
            auth=AUTH,
            json={"status": "not_yet"},
        )

        assert rejected_write.status_code == 405

        missing = client.get(
            "/api/record/missing-record",
            auth=AUTH,
        )

        assert missing.status_code == 404

    assert proof.model_dump(mode="json") == before

    assert record_reads == [
        "shared-record",
        "shared-record",
        "missing-record",
    ]
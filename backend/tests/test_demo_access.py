import base64

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.security.demo_access import (
    DemoAccessConfig,
    DemoAccessMiddleware,
)


USERNAME = "demo-user"
PASSWORD = "test-password:123"


def make_config(enabled=True):
    return DemoAccessConfig(
        enabled=enabled,
        username=USERNAME,
        password=PASSWORD,
    )


def basic_header(username, password):
    credentials = f"{username}:{password}"

    encoded = base64.b64encode(
        credentials.encode("utf-8")
    ).decode("ascii")

    return {
        "Authorization": f"Basic {encoded}"
    }


def make_test_app(config):
    app = FastAPI()

    app.add_middleware(
        DemoAccessMiddleware,
        config=config,
    )

    @app.get("/")
    async def homepage():
        return {"page": "homepage"}

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.post("/api/discover")
    async def discover():
        return {"endpoint": "discover"}

    @app.get("/api/session/{session_id}")
    async def session(session_id: str):
        return {"session_id": session_id}

    @app.get("/api/record/{record_id}")
    async def record(record_id: str):
        return {"record_id": record_id}

    @app.get("/assets/app.js")
    async def asset():
        return {"asset": "app.js"}

    return app


def test_disabled_gate_allows_requests():
    app = make_test_app(
        DemoAccessConfig(enabled=False)
    )

    with TestClient(app) as client:
        assert client.get("/").status_code == 200
        assert client.post(
            "/api/discover"
        ).status_code == 200


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/"),
        ("POST", "/api/discover"),
        ("GET", "/api/session/session-1"),
        ("GET", "/api/record/record-1"),
        ("GET", "/assets/app.js"),
        ("GET", "/docs"),
        ("GET", "/redoc"),
        ("GET", "/openapi.json"),
    ],
)
def test_missing_credentials_are_rejected(
    method,
    path,
):
    app = make_test_app(make_config())

    with TestClient(app) as client:
        response = client.request(method, path)

    assert response.status_code == 401

    assert response.json()["error"]["code"] == (
        "DEMO_ACCESS_REQUIRED"
    )

    assert response.headers[
        "www-authenticate"
    ].startswith('Basic realm="OneThing Demo"')

    assert response.headers["cache-control"] == (
        "no-store"
    )


@pytest.mark.parametrize(
    "username,password",
    [
        ("wrong-user", PASSWORD),
        (USERNAME, "wrong-password"),
        ("wrong-user", "wrong-password"),
    ],
)
def test_invalid_credentials_are_rejected(
    username,
    password,
):
    app = make_test_app(make_config())

    with TestClient(app) as client:
        response = client.get(
            "/",
            headers=basic_header(username, password),
        )

    assert response.status_code == 401

    assert PASSWORD not in response.text
    assert USERNAME not in response.text


@pytest.mark.parametrize(
    "authorization",
    [
        "Bearer invalid-token",
        "Basic",
        "Basic ",
        "Basic !!!",
        "Basic bm9jb2xvbg==",
        "Basic /w==",
        "Basic " + "A" * 4097,
    ],
)
def test_malformed_authorization_is_rejected(
    authorization,
):
    app = make_test_app(make_config())

    with TestClient(app) as client:
        response = client.get(
            "/",
            headers={
                "Authorization": authorization
            },
        )

    assert response.status_code == 401


def test_valid_credentials_allow_access():
    app = make_test_app(make_config())
    headers = basic_header(USERNAME, PASSWORD)

    with TestClient(app) as client:
        assert client.get(
            "/", headers=headers
        ).status_code == 200

        assert client.post(
            "/api/discover", headers=headers
        ).status_code == 200

        assert client.get(
            "/api/session/session-1",
            headers=headers,
        ).status_code == 200

        assert client.get(
            "/api/record/record-1",
            headers=headers,
        ).status_code == 200

        assert client.get(
            "/assets/app.js",
            headers=headers,
        ).status_code == 200

        assert client.get(
            "/openapi.json",
            headers=headers,
        ).status_code == 200


def test_basic_scheme_is_case_insensitive():
    app = make_test_app(make_config())

    header = basic_header(USERNAME, PASSWORD)

    header["Authorization"] = header[
        "Authorization"
    ].replace("Basic ", "basic ", 1)

    with TestClient(app) as client:
        response = client.get("/", headers=header)

    assert response.status_code == 200


def test_health_is_available_without_credentials():
    app = make_test_app(make_config())

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/health"),
        ("GET", "/health/"),
        ("GET", "/health/private"),
    ],
)
def test_health_exemption_is_exact(method, path):
    app = make_test_app(make_config())

    with TestClient(app) as client:
        response = client.request(
            method,
            path,
            follow_redirects=False,
        )

    assert response.status_code == 401


def test_unauthorized_request_never_reaches_endpoint():
    calls = []
    app = FastAPI()

    app.add_middleware(
        DemoAccessMiddleware,
        config=make_config(),
    )

    @app.post("/api/discover")
    async def discover():
        calls.append("called")
        return {"ok": True}

    with TestClient(app) as client:
        response = client.post("/api/discover")

        assert response.status_code == 401
        assert calls == []

        authorized = client.post(
            "/api/discover",
            headers=basic_header(USERNAME, PASSWORD),
        )

        assert authorized.status_code == 200
        assert calls == ["called"]


def test_environment_configuration_defaults_to_disabled(
    monkeypatch,
):
    monkeypatch.delenv(
        "DEMO_ACCESS_ENABLED",
        raising=False,
    )

    monkeypatch.delenv(
        "DEMO_ACCESS_USERNAME",
        raising=False,
    )

    monkeypatch.delenv(
        "DEMO_ACCESS_PASSWORD",
        raising=False,
    )

    config = DemoAccessConfig.from_environment()

    assert config.enabled is False


def test_enabled_environment_configuration(monkeypatch):
    monkeypatch.setenv(
        "DEMO_ACCESS_ENABLED", "true"
    )

    monkeypatch.setenv(
        "DEMO_ACCESS_USERNAME", USERNAME
    )

    monkeypatch.setenv(
        "DEMO_ACCESS_PASSWORD", PASSWORD
    )

    config = DemoAccessConfig.from_environment()

    assert config.enabled is True
    assert config.username == USERNAME
    assert config.password == PASSWORD


@pytest.mark.parametrize(
    "username,password",
    [
        ("", PASSWORD),
        ("   ", PASSWORD),
        (USERNAME, ""),
        (USERNAME, "   "),
        ("invalid:user", PASSWORD),
    ],
)
def test_invalid_enabled_configuration_is_rejected(
    username,
    password,
):
    with pytest.raises(ValueError):
        DemoAccessConfig(
            enabled=True,
            username=username,
            password=password,
        )


def test_invalid_enabled_flag_is_rejected(monkeypatch):
    monkeypatch.setenv(
        "DEMO_ACCESS_ENABLED", "invalid"
    )

    with pytest.raises(
        ValueError,
        match="DEMO_ACCESS_ENABLED",
    ):
        DemoAccessConfig.from_environment()


def test_config_repr_does_not_expose_credentials():
    config = make_config()

    assert USERNAME not in repr(config)
    assert PASSWORD not in repr(config)
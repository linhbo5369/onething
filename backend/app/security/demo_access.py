from __future__ import annotations

import base64
import binascii
import os
import secrets
from dataclasses import dataclass, field

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


@dataclass(frozen=True)
class DemoAccessConfig:
    enabled: bool = False
    username: str = field(default="", repr=False)
    password: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        if not self.enabled:
            return

        if not self.username.strip():
            raise ValueError(
                "DEMO_ACCESS_USERNAME must not be empty"
            )

        if ":" in self.username:
            raise ValueError(
                "DEMO_ACCESS_USERNAME must not contain a colon"
            )

        if not self.password.strip():
            raise ValueError(
                "DEMO_ACCESS_PASSWORD must not be empty"
            )

    @classmethod
    def from_environment(cls) -> DemoAccessConfig:
        raw_enabled = os.getenv(
            "DEMO_ACCESS_ENABLED", "false"
        ).strip().lower()

        if raw_enabled not in {"true", "false"}:
            raise ValueError(
                "DEMO_ACCESS_ENABLED must be true or false"
            )

        return cls(
            enabled=raw_enabled == "true",
            username=os.getenv("DEMO_ACCESS_USERNAME", ""),
            password=os.getenv("DEMO_ACCESS_PASSWORD", ""),
        )


def _valid_credentials(
    authorization: str,
    config: DemoAccessConfig,
) -> bool:
    scheme, separator, encoded = authorization.partition(" ")

    if (
        not separator
        or scheme.lower() != "basic"
        or not encoded
        or len(encoded) > 4096
    ):
        return False

    try:
        decoded = base64.b64decode(
            encoded,
            validate=True,
        ).decode("utf-8")

    except (binascii.Error, UnicodeError, ValueError):
        return False

    username, separator, password = decoded.partition(":")

    if not separator:
        return False

    username_matches = secrets.compare_digest(
        username.encode("utf-8"),
        config.username.encode("utf-8"),
    )

    password_matches = secrets.compare_digest(
        password.encode("utf-8"),
        config.password.encode("utf-8"),
    )

    return username_matches and password_matches


class DemoAccessMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        *,
        config: DemoAccessConfig,
    ) -> None:
        super().__init__(app)
        self.config = config

    async def dispatch(self, request: Request, call_next):
        if not self.config.enabled:
            return await call_next(request)

        if (
            request.method == "GET"
            and request.url.path == "/health"
        ):
            return await call_next(request)

        authorization = request.headers.get(
            "authorization", ""
        )

        if not _valid_credentials(
            authorization,
            self.config,
        ):
            return JSONResponse(
                status_code=401,
                content={
                    "error": {
                        "code": "DEMO_ACCESS_REQUIRED",
                        "message": "Demo authentication required.",
                    }
                },
                headers={
                    "WWW-Authenticate": (
                        'Basic realm="OneThing Demo", '
                        'charset="UTF-8"'
                    ),
                    "Cache-Control": "no-store",
                },
            )

        return await call_next(request)
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute


class LearningErrorRoute(APIRoute):
    def get_route_handler(
        self,
    ) -> Callable[
        [Request],
        Coroutine[Any, Any, Response],
    ]:
        original_handler = super().get_route_handler()

        async def custom_handler(
            request: Request,
        ) -> Response:
            try:
                return await original_handler(request)

            except RequestValidationError:
                return JSONResponse(
                    status_code=422,
                    content={
                        "error": {
                            "code": "VALIDATION_ERROR",
                            "message": (
                                "Invalid learning request. "
                                "Check the submitted fields."
                            ),
                        }
                    },
                )

        return custom_handler
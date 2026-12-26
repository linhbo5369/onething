from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.routing import APIRouter

from app.discovery.router import router as discovery_router
from app.evidence.router import router as evidence_router
from app.learning.router import router as learning_router
from app.security import (
    LLMRateLimitMiddleware,
    RateLimitConfig,
    SlidingWindowRateLimiter,
)
from app.security.budget import global_request_budget_from_environment
from app.security.concurrency import (
    deployment_security_enabled,
    max_concurrent_requests_from_environment,
)
from app.security.demo_access import (
    DemoAccessConfig,
    DemoAccessMiddleware,
)


env_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=env_path, override=False)

app = FastAPI(title="onething API")

if deployment_security_enabled():
    max_concurrent_requests_from_environment()
    global_request_budget_from_environment()

    app.add_middleware(
        LLMRateLimitMiddleware,
        limiter=SlidingWindowRateLimiter(
            RateLimitConfig.from_environment()
        ),
    )

demo_access_config = DemoAccessConfig.from_environment()

if demo_access_config.enabled:
    app.add_middleware(
        DemoAccessMiddleware,
        config=demo_access_config,
    )

api_router = APIRouter(prefix="/api")
api_router.include_router(discovery_router)
api_router.include_router(learning_router)
api_router.include_router(evidence_router)
app.include_router(api_router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}

import os

from fastapi import FastAPI
from fastapi.routing import APIRouter

from app.discovery.router import router as discovery_router
from app.evidence.router import router as evidence_router
from app.learning.router import router as learning_router
from app.security import LLMRateLimitMiddleware, RateLimitConfig, SlidingWindowRateLimiter


def _deployment_security_enabled() -> bool:
    raw_value = os.getenv("DEPLOYMENT_SECURITY_ENABLED", "false").strip().lower()
    if raw_value not in {"true", "false"}:
        raise ValueError("DEPLOYMENT_SECURITY_ENABLED must be 'true' or 'false'")
    return raw_value == "true"


app = FastAPI(title="onething API")
if _deployment_security_enabled():
    app.add_middleware(
        LLMRateLimitMiddleware,
        limiter=SlidingWindowRateLimiter(RateLimitConfig.from_environment()),
    )

api_router = APIRouter(prefix="/api")
api_router.include_router(discovery_router)
api_router.include_router(learning_router)
api_router.include_router(evidence_router)
app.include_router(api_router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}

from fastapi import FastAPI
from fastapi.routing import APIRouter

from app.discovery.router import router as discovery_router
from app.evidence.router import router as evidence_router
from app.learning.router import router as learning_router

app = FastAPI(title="onething API")
api_router = APIRouter(prefix="/api")
api_router.include_router(discovery_router)
api_router.include_router(learning_router)
api_router.include_router(evidence_router)
app.include_router(api_router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}

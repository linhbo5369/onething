from fastapi import APIRouter

router = APIRouter(tags=["evidence"])


@router.get("/evidence")
async def evidence_placeholder() -> dict[str, str]:
    return {"status": "not_implemented"}
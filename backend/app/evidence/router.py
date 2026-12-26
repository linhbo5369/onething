from fastapi import APIRouter

router = APIRouter(prefix="/evidence", tags=["evidence"])


@router.get("")
async def evidence_placeholder() -> dict[str, str]:
    return {"status": "not_implemented"}

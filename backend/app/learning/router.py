from fastapi import APIRouter

router = APIRouter(prefix="/learning", tags=["learning"])


@router.get("")
async def learning_placeholder() -> dict[str, str]:
    return {"status": "not_implemented"}

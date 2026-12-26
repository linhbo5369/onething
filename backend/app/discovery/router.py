from fastapi import APIRouter

router = APIRouter(prefix="/discovery", tags=["discovery"])


@router.get("")
async def discovery_placeholder() -> dict[str, str]:
    return {"status": "not_implemented"}

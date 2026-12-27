import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from fastapi.responses import RedirectResponse

from app.schemas.learning import LearningSession
from app.store import store
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.learning.service import SessionError, session_service

from app.schemas.learning import (
    CompleteNodeRequest,
    CreateSessionRequest,
    ExtendRequest,
    LessonContent,
    ReplanRequest,
)

from app.schemas.public import (
    PublicLearningSession,
    PublicReplanResponse,
    to_public_replan_response,
    to_public_session,
)

from app.learning.error_route import LearningErrorRoute


router = APIRouter(
    tags=["learning"],
    route_class=LearningErrorRoute,
)

def session_error_response(
    error: SessionError,
) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code,
        content={
            "error": {
                "code": error.code,
                "message": error.message,
            }
        },
    )


@router.post(
    "/session",
    response_model=PublicLearningSession,
    status_code=201,
)
async def create_session(
    request: CreateSessionRequest,
):
    try:
        session = session_service.create_session(request)

        return to_public_session(session)

    except SessionError as error:
        return session_error_response(error)


@router.get(
    "/session/{session_id}",
    response_model=PublicLearningSession,
)
async def get_session(session_id: str):
    try:
        session = session_service.get_session(session_id)

        return to_public_session(session)

    except SessionError as error:
        return session_error_response(error)

@router.post(
    "/session/{session_id}/nodes/{node_id}/complete",
    response_model=PublicLearningSession,
)
async def complete_node(
    session_id: str,
    node_id: str,
    request: CompleteNodeRequest,
):
    try:
        session = session_service.complete_node(
            session_id,
            node_id,
            request,
        )

        return to_public_session(session)

    except SessionError as error:
        return session_error_response(error)

@router.post(
    "/session/{session_id}/extend",
    response_model=PublicLearningSession,
)
async def extend_session(
    session_id: str,
    request: ExtendRequest,
):
    try:
        session = session_service.extend_session(
            session_id,
            request,
        )

        return to_public_session(session)

    except SessionError as error:
        return session_error_response(error)


@router.post(
    "/session/{session_id}/replan",
    response_model=PublicReplanResponse,
)
async def replan_session(
    session_id: str,
    request: ReplanRequest,
):
    try:
        response = session_service.replan_session(
            session_id,
            request,
        )

        return to_public_replan_response(response)

    except SessionError as error:
        return session_error_response(error)

@router.get(
    "/session/{session_id}/nodes/{node_id}/lesson",
    response_model=LessonContent,
)
async def get_lesson(
    session_id: str,
    node_id: str,
):
    try:
        lesson = await session_service.get_lesson(
            session_id,
            node_id,
        )

        return lesson

    except SessionError as error:
        return session_error_response(error)

@router.get("/demo/git", include_in_schema=False)
async def create_git_demo():
    if os.getenv("DEMO_ACCESS_ENABLED", "").strip().lower() != "true":
        raise HTTPException(status_code=404)

    fixture_path = (
        Path(__file__).resolve().parents[3]
        / "fixtures"
        / "git_session.json"
    )

    data = json.loads(
        fixture_path.read_text(encoding="utf-8")
    )

    now = datetime.now(timezone.utc)
    session_id = str(uuid4())
    duration = data["contract"]["time_budget_minutes"]

    session = LearningSession(
        session_id=session_id,
        contract=data["contract"],
        graph=data["graph"],
        challenge=data["challenge"],
        source="fixture",
        started_at=now,
        deadline_at=now + timedelta(minutes=duration),
        remaining_seconds=duration * 60,
        current_node_id="repo",
    )

    store.save_session(session)

    store.initialize_practice(
        session_id,
        session.challenge.initial_state,
        session.challenge.challenge_id,
        session.contract.goal_version,
    )

    return RedirectResponse(
        url=f"/learn?session_id={session_id}",
        status_code=303,
        headers={"Cache-Control": "no-store"},
    )
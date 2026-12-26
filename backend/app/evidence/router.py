from fastapi import APIRouter
from datetime import datetime, timezone
from uuid import uuid4

from fastapi.responses import JSONResponse

from app.evidence.mcq_grader import grade_mcq
from app.schemas.evidence import AssessmentRequest, Evidence, ProofOfLearning
from app.store import store

router = APIRouter(tags=["evidence"])


@router.get("/evidence")
async def evidence_placeholder() -> dict[str, str]:
    return {"status": "not_implemented"}

def assessment_error(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


@router.post("/assessment", response_model=ProofOfLearning)
async def assess(request: AssessmentRequest):
    session = store.get_session(request.session_id)
    if session is None:
        return assessment_error(404, "session_not_found", "Session not found.")

    challenge = session.challenge
    if (
        request.challenge_id != challenge.challenge_id
        or request.goal_version != session.contract.goal_version
    ):
        return assessment_error(
            409, "assessment_mismatch", "The challenge or goal version has changed."
        )

    if challenge.type != "mcq":
        return assessment_error(
            501, "assessment_not_implemented", "This assessment type is not available yet."
        )

    mcq = challenge.mcq
    if mcq is None:
        return assessment_error(500, "invalid_challenge", "The MCQ is incomplete.")

    # Only grade criteria whose meaning is defined by the selected option.
    if any(c.check_type != "mcq_correct" for c in challenge.success_criteria):
        return assessment_error(
            422, "unsupported_rubric", "This rubric cannot be graded by option selection."
        )

    try:
        passed = grade_mcq(
            selected_option_id=request.selected_option_id,
            correct_option_id=mcq.correct_option_id,
            option_ids=[option.option_id for option in mcq.options],
        )
    except ValueError:
        return assessment_error(
            422, "invalid_selection", "Select a valid option before submitting."
        )

    now = datetime.now(timezone.utc)
    assisted = any(
        hint.get("challenge_id") == challenge.challenge_id
        and hint.get("goal_version") == request.goal_version
        for hint in store.get_hints(session.session_id)
    )

    evidence = [
        Evidence(
            evidence_id=str(uuid4()),
            session_id=session.session_id,
            challenge_id=challenge.challenge_id,
            goal_version=request.goal_version,
            criterion_id=criterion.criterion_id,
            passed=passed,
            feedback="Correct selection." if passed else "Incorrect selection.",
            assisted=assisted,
            created_at=now,
        )
        for criterion in challenge.success_criteria
    ]

    proof = ProofOfLearning(
        record_id=str(uuid4()),
        session_id=session.session_id,
        goal_version=request.goal_version,
        challenge_id=challenge.challenge_id,
        agreed_goal=session.contract.agreed_goal,
        status="passed" if passed else "not_yet",
        evidence=evidence,
        created_at=now,
    )

    store.save_record(proof)
    session.evidence_ids.extend(item.evidence_id for item in evidence)
    store.save_session(session)
    return proof

@router.get("/record/{record_id}", response_model=ProofOfLearning)
async def get_record(record_id: str):
    record = store.get_record(record_id)
    if record is None:
        return assessment_error(404, "record_not_found", "Proof record not found.")
    return record
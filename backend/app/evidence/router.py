from copy import deepcopy
from datetime import datetime, timezone

from fastapi import APIRouter
from uuid import uuid4

from fastapi.responses import JSONResponse

from app.evidence.mcq_grader import grade_mcq
from app.evidence.git_grader import grade_git
from app.evidence.git_simulator import (
    commit_changes,
    create_branch,
    create_git_state,
    stage_files,
    switch_branch,
    unstage_files,
)
from app.schemas.evidence import (
    AssessmentRequest,
    Evidence,
    GitActionRequest,
    GitActionResponse,
    ProofOfLearning,
)
from app.learning.service import SessionError, SessionService
from app.store import store

session_service = SessionService(store)

router = APIRouter(tags=["evidence"])


@router.get("/evidence")
async def evidence_placeholder() -> dict[str, str]:
    return {"status": "not_implemented"}

def assessment_error(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def git_action_error(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def _lifecycle_error(error: SessionError, error_factory) -> JSONResponse:
    return error_factory(error.status_code, error.code, error.message)


def _active_session(session_id: str, error_factory):
    try:
        session = session_service.get_session(session_id)
    except SessionError as error:
        return None, _lifecycle_error(error, error_factory)
    if session.status != "active":
        error = SessionError(
            code="SESSION_NOT_ACTIVE",
            message="The learning session is not active.",
            status_code=409,
        )
        return None, _lifecycle_error(error, error_factory)
    return session, None


def _request_mismatch(session, challenge_id: str, goal_version: int, error_factory):
    if session.contract.goal_version != goal_version:
        error = SessionError(
            code="STALE_GOAL_VERSION",
            message="The learning goal has changed.",
            status_code=409,
        )
        return _lifecycle_error(error, error_factory)
    if session.challenge.challenge_id != challenge_id:
        error = SessionError(
            code="CHALLENGE_MISMATCH",
            message="The challenge has changed.",
            status_code=409,
        )
        return _lifecycle_error(error, error_factory)
    return None


@router.post("/session/{session_id}/git/action", response_model=GitActionResponse)
async def git_action(session_id: str, request: GitActionRequest):
    session, error_response = _active_session(session_id, git_action_error)
    if error_response is not None:
        return error_response

    mismatch = _request_mismatch(
        session, request.challenge_id, request.goal_version, git_action_error
    )
    if mismatch is not None:
        return mismatch

    challenge = session.challenge
    goal_version = session.contract.goal_version
    if challenge.type != "git":
        return git_action_error(
            409, "CHALLENGE_MISMATCH", "The challenge is not a Git challenge."
        )
    if request.action in {"push", "create_pr"}:
        return git_action_error(400, "invalid_action", "This Git action is not available.")

    required_arguments = {
        "status": set(),
        "create_branch": {"branch_name"},
        "switch_branch": {"branch_name"},
        "stage": {"files"},
        "unstage": {"files"},
        "commit": {"message"},
        "reset": set(),
    }
    if request.action not in required_arguments:
        return git_action_error(400, "invalid_action", "Unsupported Git action.")
    arguments = request.arguments
    if set(arguments) != required_arguments[request.action]:
        return git_action_error(400, "invalid_action", "Invalid arguments for Git action.")
    if request.action in {"create_branch", "switch_branch", "commit"}:
        key = "message" if request.action == "commit" else "branch_name"
        if not isinstance(arguments[key], str):
            return git_action_error(400, "invalid_action", "Invalid arguments for Git action.")
    if request.action in {"stage", "unstage"} and (
        not isinstance(arguments["files"], list)
        or not all(isinstance(file, str) for file in arguments["files"])
    ):
        return git_action_error(400, "invalid_action", "Invalid arguments for Git action.")

    initial_state = create_git_state(challenge)
    if request.action == "status":
        store.initialize_practice(
            session_id, initial_state, challenge.challenge_id, goal_version
        )
        state = store.get_practice_state(session_id)
        if state is None:
            return git_action_error(500, "sandbox_unavailable", "Git sandbox is unavailable.")
        candidate = deepcopy(state)
    else:
        candidate = store.get_practice_state_for_version(
            session_id, initial_state, challenge.challenge_id, goal_version
        )
    try:
        if request.action == "create_branch":
            create_branch(candidate, arguments["branch_name"])
        elif request.action == "switch_branch":
            switch_branch(candidate, arguments["branch_name"])
        elif request.action == "stage":
            stage_files(candidate, arguments["files"])
        elif request.action == "unstage":
            unstage_files(candidate, arguments["files"])
        elif request.action == "commit":
            commit_changes(candidate, arguments["message"])
        elif request.action == "reset":
            candidate = create_git_state(challenge)
    except (KeyError, TypeError, ValueError, AttributeError):
        return git_action_error(400, "invalid_action", "Git action could not be applied.")

    if request.action != "status":
        store.save_practice_state(
            session_id, candidate, challenge.challenge_id, goal_version
        )
    public_state = {
        "current_branch": candidate["current_branch"],
        "branches": candidate["branches"],
        "working_tree": candidate["working_tree"],
        "staged_files": candidate["staged_files"],
        "commits": [
            {key: commit[key] for key in ("branch", "message", "files")}
            for commit in candidate["commits"]
        ],
    }
    return GitActionResponse(
        session_id=session_id,
        challenge_id=challenge.challenge_id,
        goal_version=goal_version,
        accepted=True,
        message="Status retrieved." if request.action == "status" else "Git action applied.",
        state=public_state,
    )


@router.post("/assessment", response_model=ProofOfLearning)
async def assess(request: AssessmentRequest):
    session, error_response = _active_session(request.session_id, assessment_error)
    if error_response is not None:
        return error_response

    mismatch = _request_mismatch(
        session, request.challenge_id, request.goal_version, assessment_error
    )
    if mismatch is not None:
        return mismatch

    challenge = session.challenge

    if challenge.type == "git":
        supported_shapes = {
            "current_branch": {"branch"},
            "commit_files": {"files"},
            "working_tree": {"file", "status"},
        }
        for criterion in challenge.success_criteria:
            if (
                criterion.check_type not in supported_shapes
                or not supported_shapes[criterion.check_type].issubset(criterion.expected)
            ):
                return assessment_error(
                    422, "unsupported_rubric", "This Git rubric cannot be graded."
                )

        store.initialize_practice(
            session.session_id,
            create_git_state(challenge),
            challenge.challenge_id,
            request.goal_version,
        )
        state = store.get_practice_state(session.session_id)
        if state is None:
            return assessment_error(500, "sandbox_unavailable", "Git sandbox is unavailable.")
        try:
            results = grade_git(state, challenge)
        except (KeyError, TypeError, ValueError, AttributeError):
            return assessment_error(
                422, "unsupported_rubric", "This Git rubric cannot be graded."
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
                criterion_id=result["criterion_id"],
                passed=result["passed"],
                feedback=result["feedback"],
                assisted=assisted,
                created_at=now,
            )
            for result in results
        ]
        required_ids = {
            criterion.criterion_id
            for criterion in challenge.success_criteria
            if criterion.required
        }
        required_passed = {
            item.criterion_id for item in evidence
            if item.passed and item.criterion_id in required_ids
        }
        status = (
            "passed" if required_ids.issubset(required_passed)
            else "partial" if required_passed
            else "not_yet"
        )
        proof = ProofOfLearning(
            record_id=str(uuid4()),
            session_id=session.session_id,
            goal_version=request.goal_version,
            challenge_id=challenge.challenge_id,
            agreed_goal=session.contract.agreed_goal,
            status=status,
            evidence=evidence,
            created_at=now,
        )
        store.save_record(proof)
        session.evidence_ids.extend(item.evidence_id for item in evidence)
        if status == "passed":
            session.status = "completed"
        store.save_session(session)
        return proof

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
    if proof.status == "passed":
        session.status = "completed"
    store.save_session(session)
    return proof

@router.get("/record/{record_id}", response_model=ProofOfLearning)
async def get_record(record_id: str):
    record = store.get_record(record_id)
    if record is None:
        return assessment_error(404, "record_not_found", "Proof record not found.")
    return record

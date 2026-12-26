import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas.discovery import ContractResponse
from app.schemas.evidence import Challenge, MCQContent
from app.schemas.learning import (
    LearningSession,
    ReplanResponse,
    LessonContent,
)
from app.schemas.public import (
    to_public_contract_response,
    to_public_session,
    to_public_replan_response,
)


FIXTURES_DIR = (
    Path(__file__).resolve().parents[2] / "fixtures"
)

PRIVATE_FIELDS = {
    "expected",
    "check_type",
    "correct_option_id",
    "initial_state",
}


@pytest.fixture
def mcq_data():
    return {
        "question": "Which data structure follows FIFO?",
        "options": [
            {
                "option_id": "a",
                "text": "Stack",
            },
            {
                "option_id": "b",
                "text": "Queue",
            },
        ],
        "correct_option_id": "b",
    }


@pytest.fixture
def challenge_data(mcq_data):
    return {
        "challenge_id": "mcq_test_001",
        "type": "mcq",
        "title": "Data Structures",
        "instructions": "Select the correct answer.",
        "initial_state": {},
        "mcq": mcq_data,
        "success_criteria": [
            {
                "criterion_id": "fifo",
                "description": "Identify FIFO.",
                "required": True,
                "check_type": "mcq_correct",
                "expected": {
                    "answer": "Queue",
                },
            }
        ],
    }


@pytest.fixture
def contract_data(challenge_data):
    data = json.loads(
        (FIXTURES_DIR / "git_session.json").read_text(
            encoding="utf-8"
        )
    )

    data["challenge"] = challenge_data

    data["contract"]["challenge_id"] = (
        challenge_data["challenge_id"]
    )

    data["contract"]["success_criteria"] = (
        challenge_data["success_criteria"]
    )

    return ContractResponse.model_validate(data)


@pytest.fixture
def session_data(contract_data):
    now = datetime.now(timezone.utc)

    return LearningSession(
        session_id="test_session_001",
        contract=contract_data.contract,
        graph=contract_data.graph,
        challenge=contract_data.challenge,
        source=contract_data.source,
        started_at=now,
        deadline_at=now + timedelta(minutes=30),
        remaining_seconds=1800,
    )


def assert_no_private_fields(data):
    if isinstance(data, dict):
        assert PRIVATE_FIELDS.isdisjoint(data.keys())

        for value in data.values():
            assert_no_private_fields(value)

    elif isinstance(data, list):
        for item in data:
            assert_no_private_fields(item)


def test_valid_mcq(mcq_data):
    mcq = MCQContent.model_validate(mcq_data)

    assert mcq.correct_option_id == "b"
    assert len(mcq.options) == 2


def test_mcq_requires_two_options(mcq_data):
    mcq_data["options"] = mcq_data["options"][:1]

    with pytest.raises(ValidationError):
        MCQContent.model_validate(mcq_data)


def test_mcq_rejects_duplicate_option_ids(mcq_data):
    mcq_data["options"][1]["option_id"] = "a"

    with pytest.raises(ValidationError):
        MCQContent.model_validate(mcq_data)


def test_mcq_rejects_unknown_correct_option(mcq_data):
    mcq_data["correct_option_id"] = "unknown"

    with pytest.raises(ValidationError):
        MCQContent.model_validate(mcq_data)


def test_challenge_requires_mcq_content(challenge_data):
    challenge_data["mcq"] = None

    with pytest.raises(ValidationError):
        Challenge.model_validate(challenge_data)


def test_non_mcq_rejects_mcq_content(challenge_data):
    challenge_data["type"] = "git"

    with pytest.raises(ValidationError):
        Challenge.model_validate(challenge_data)


def test_challenge_rejects_duplicate_criteria(
    challenge_data,
):
    criterion = challenge_data["success_criteria"][0]

    challenge_data["success_criteria"].append(
        criterion.copy()
    )

    with pytest.raises(ValidationError):
        Challenge.model_validate(challenge_data)


def test_challenge_requires_required_criterion(
    challenge_data,
):
    challenge_data["success_criteria"][0]["required"] = (
        False
    )

    with pytest.raises(ValidationError):
        Challenge.model_validate(challenge_data)


def test_public_contract_hides_private_fields(
    contract_data,
):
    public = to_public_contract_response(
        contract_data
    )

    assert_no_private_fields(
        public.model_dump(mode="json")
    )

    assert public.challenge.mcq is not None
    assert len(public.challenge.mcq.options) == 2

    assert (
        contract_data.challenge.mcq.correct_option_id
        == "b"
    )


def test_public_session_hides_private_fields(
    session_data,
):
    public = to_public_session(session_data)

    assert_no_private_fields(
        public.model_dump(mode="json")
    )

    assert public.session_id == session_data.session_id
    assert public.source == session_data.source


def test_public_replan_hides_private_fields(
    session_data,
):
    internal = ReplanResponse(
        session=session_data,
        outcome="unchanged",
        reason="Current plan is feasible.",
    )

    public = to_public_replan_response(internal)

    assert_no_private_fields(
        public.model_dump(mode="json")
    )

    assert public.outcome == "unchanged"


def test_public_graph_is_independent(contract_data):
    public = to_public_contract_response(
        contract_data
    )

    original_title = (
        contract_data.graph.nodes[0].title
    )

    public.graph.nodes[0].title = "Modified"

    assert (
        contract_data.graph.nodes[0].title
        == original_title
    )


def test_session_requires_source(session_data):
    data = session_data.model_dump()

    del data["source"]

    with pytest.raises(ValidationError):
        LearningSession.model_validate(data)


def test_valid_lesson_content():
    lesson = LessonContent(
        node_id="fifo",
        title="FIFO",
        explanation="First in, first out.",
        examples=["A queue of customers."],
        key_takeaways=[
            "The first inserted item leaves first."
        ],
    )

    assert lesson.node_id == "fifo"
    assert len(lesson.key_takeaways) == 1


def test_lesson_requires_key_takeaways():
    with pytest.raises(ValidationError):
        LessonContent(
            node_id="fifo",
            title="FIFO",
            explanation="First in, first out.",
            key_takeaways=[],
        )
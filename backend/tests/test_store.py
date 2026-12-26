
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest

from app.store import InMemoryStore
from app.schemas.discovery import ContractResponse
from app.schemas.learning import LearningSession
from app.schemas.evidence import ProofOfLearning


FIXTURES_DIR = (
    Path(__file__).resolve().parents[2] / "fixtures"
)


@pytest.fixture
def store():
    return InMemoryStore()


@pytest.fixture
def contract_data():
    data = json.loads(
        (FIXTURES_DIR / "git_session.json").read_text(
            encoding="utf-8"
        )
    )

    return ContractResponse.model_validate(data)


def make_session(data):
    now = datetime.now(timezone.utc)

    return LearningSession(
        session_id=str(uuid4()),
        contract=data.contract.model_copy(deep=True),
        graph=data.graph.model_copy(deep=True),
        challenge=data.challenge.model_copy(deep=True),
        source="fixture",
        started_at=now,
        deadline_at=now + timedelta(
            minutes=data.contract.time_budget_minutes
        ),
        remaining_seconds=(
            data.contract.time_budget_minutes * 60
        ),
    )


# S01
def test_empty_store(store):
    assert store.contracts == {}
    assert store.sessions == {}
    assert store.practice_states == {}
    assert store.records == {}
    assert store.hint_history == {}

    assert store.get_contract("missing") is None
    assert store.get_session("missing") is None
    assert store.get_record("missing") is None
    assert store.get_practice_state("missing") is None
    assert store.get_hints("missing") == []


# S02
def test_save_and_get_contract(store, contract_data):
    store.save_contract(contract_data)

    result = store.get_contract(
        contract_data.contract.contract_id
    )

    assert result == contract_data


# S03
def test_contract_isolation(store, contract_data):
    contract_id = contract_data.contract.contract_id
    original_topic = contract_data.contract.topic

    store.save_contract(contract_data)

    contract_data.contract.topic = "Changed input"

    result = store.get_contract(contract_id)

    assert result.contract.topic == original_topic

    result.contract.topic = "Changed output"

    assert (
        store.get_contract(contract_id).contract.topic
        == original_topic
    )


# S04
def test_save_and_get_session(store, contract_data):
    session = make_session(contract_data)

    store.save_session(session)

    result = store.get_session(session.session_id)

    assert result == session


# S05
def test_session_isolation(store, contract_data):
    session = make_session(contract_data)

    store.save_session(session)

    session.remaining_seconds = 0

    result = store.get_session(session.session_id)

    assert result.remaining_seconds > 0

    result.status = "expired"

    assert (
        store.get_session(session.session_id).status
        == "active"
    )


# S06
def test_practice_isolation(store, contract_data):
    session_a = make_session(contract_data)
    session_b = make_session(contract_data)

    store.save_session(session_a)
    store.save_session(session_b)

    initial_state = {
        "current_branch": "main",
        "staged_files": [],
    }

    store.initialize_practice(
        session_a.session_id, initial_state
    )

    store.initialize_practice(
        session_b.session_id, initial_state
    )

    state_a = store.get_practice_state(
        session_a.session_id
    )

    state_a["current_branch"] = "feature/docs"
    state_a["staged_files"].append("README.md")

    store.save_practice_state(
        session_a.session_id, state_a
    )

    state_b = store.get_practice_state(
        session_b.session_id
    )

    assert state_b["current_branch"] == "main"
    assert state_b["staged_files"] == []
    assert initial_state["staged_files"] == []

    state_a["staged_files"].append("notes.txt")

    assert store.get_practice_state(
        session_a.session_id
    )["staged_files"] == ["README.md"]


# S07
def test_practice_initialization(store, contract_data):
    session = make_session(contract_data)

    store.save_session(session)

    store.initialize_practice(
        session.session_id,
        {"current_branch": "main"},
    )

    store.save_practice_state(
        session.session_id,
        {"current_branch": "feature/docs"},
    )

    store.initialize_practice(
        session.session_id,
        {"current_branch": "main"},
    )

    assert store.get_practice_state(
        session.session_id
    )["current_branch"] == "feature/docs"


# S08
def test_unknown_session(store):
    with pytest.raises(KeyError):
        store.initialize_practice("missing", {})

    with pytest.raises(KeyError):
        store.save_practice_state("missing", {})

    with pytest.raises(KeyError):
        store.add_hint("missing", {})


# S09
def test_save_and_get_record(store, contract_data):
    session = make_session(contract_data)

    store.save_session(session)

    record = ProofOfLearning(
        record_id=str(uuid4()),
        session_id=session.session_id,
        goal_version=session.contract.goal_version,
        challenge_id=session.challenge.challenge_id,
        agreed_goal=session.contract.agreed_goal,
        status="not_yet",
        evidence=[],
        created_at=datetime.now(timezone.utc),
    )

    store.save_record(record)

    result = store.get_record(record.record_id)

    assert result == record

    result.status = "passed"

    assert (
        store.get_record(record.record_id).status
        == "not_yet"
    )


# S10
def test_hint_history(store, contract_data):
    session = make_session(contract_data)

    store.save_session(session)

    hint = {
        "node_id": "branch",
        "hint_type": "concept",
    }

    store.add_hint(session.session_id, hint)

    hint["hint_type"] = "changed"

    history = store.get_hints(session.session_id)

    assert len(history) == 1
    assert history[0]["hint_type"] == "concept"

    history.clear()

    assert len(
        store.get_hints(session.session_id)
    ) == 1


# S11
def test_clear_store(store, contract_data):
    session = make_session(contract_data)

    store.save_contract(contract_data)
    store.save_session(session)

    store.initialize_practice(
        session.session_id, {"value": 1}
    )

    store.add_hint(
        session.session_id, {"hint": "example"}
    )

    store.save_record(
        ProofOfLearning(
            record_id=str(uuid4()),
            session_id=session.session_id,
            goal_version=session.contract.goal_version,
            challenge_id=session.challenge.challenge_id,
            agreed_goal=session.contract.agreed_goal,
            status="not_yet",
            evidence=[],
            created_at=datetime.now(timezone.utc),
        )
    )

    store.clear()

    assert store.contracts == {}
    assert store.sessions == {}
    assert store.practice_states == {}
    assert store.records == {}
    assert store.hint_history == {}

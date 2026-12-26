import json
from pathlib import Path

import pytest

from app.schemas.evidence import Challenge
from app.evidence.git_grader import grade_git
from app.evidence.git_simulator import (
    create_git_state,
    create_branch,
    switch_branch,
    stage_files,
    unstage_files,
    commit_changes,
)


@pytest.fixture
def challenge():
    path = (
        Path(__file__).resolve().parents[2]
        / "fixtures"
        / "git_session.json"
    )

    data = json.loads(path.read_text(encoding="utf-8"))

    return Challenge.model_validate(data["challenge"])


@pytest.fixture
def state(challenge):
    return create_git_state(challenge)


def test_state_is_independent(challenge, state):
    create_branch(state, "feature/docs")

    assert "feature/docs" not in challenge.initial_state["branches"]


def test_create_and_switch_branch(state):
    create_branch(state, "feature/docs")
    switch_branch(state, "feature/docs")

    assert state["current_branch"] == "feature/docs"


def test_duplicate_branch_rejected(state):
    with pytest.raises(ValueError):
        create_branch(state, "main")


def test_unknown_branch_rejected(state):
    with pytest.raises(ValueError):
        switch_branch(state, "unknown")


def test_stage_and_unstage(state):
    stage_files(state, ["README.md", "notes.txt"])
    unstage_files(state, ["notes.txt"])

    assert state["staged_files"] == ["README.md"]

    assert (
        state["working_tree"]["notes.txt"]
        == "modified_unstaged"
    )


def test_invalid_stage_does_not_mutate_state(state):
    with pytest.raises(ValueError):
        stage_files(state, ["README.md", "unknown.txt"])

    assert state["staged_files"] == []

    assert (
        state["working_tree"]["README.md"]
        == "modified_unstaged"
    )


def test_empty_commit_rejected(state):
    with pytest.raises(ValueError):
        commit_changes(state, "Update README")


def test_blank_commit_message_rejected(state):
    stage_files(state, ["README.md"])

    with pytest.raises(ValueError):
        commit_changes(state, "   ")

    assert state["staged_files"] == ["README.md"]
    assert state["commits"] == []


def test_selective_commit_passes_all_criteria(state, challenge):
    create_branch(state, "feature/docs")
    switch_branch(state, "feature/docs")

    stage_files(state, ["README.md", "notes.txt"])
    unstage_files(state, ["notes.txt"])

    commit_changes(state, "Update README")

    results = grade_git(state, challenge)

    assert len(results) == 3
    assert all(result["passed"] for result in results)

    assert state["commits"][0]["files"] == ["README.md"]
    assert state["staged_files"] == []


def test_committing_both_files_fails(state, challenge):
    create_branch(state, "feature/docs")
    switch_branch(state, "feature/docs")

    stage_files(state, ["README.md", "notes.txt"])
    commit_changes(state, "Update files")

    results = {
        result["criterion_id"]: result["passed"]
        for result in grade_git(state, challenge)
    }

    assert results["correct_branch"] is True
    assert results["readme_committed"] is False
    assert results["notes_preserved"] is False


def test_wrong_branch_fails_criterion(state, challenge):
    stage_files(state, ["README.md"])
    commit_changes(state, "Update README")

    results = {
        result["criterion_id"]: result["passed"]
        for result in grade_git(state, challenge)
    }

    assert results["correct_branch"] is False
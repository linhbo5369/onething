from copy import deepcopy
from typing import Any

from app.schemas.evidence import Challenge


def create_git_state(challenge: Challenge) -> dict[str, Any]:
    if challenge.type != "git":
        raise ValueError("A Git challenge is required.")

    return deepcopy(challenge.initial_state)

def create_branch(state: dict[str, Any], branch_name: str) -> None:
    if not branch_name.strip():
        raise ValueError("Branch name is required.")

    if branch_name in state["branches"]:
        raise ValueError(f"Branch already exists: {branch_name}")

    state["branches"].append(branch_name)


def switch_branch(state: dict[str, Any], branch_name: str) -> None:
    if branch_name not in state["branches"]:
        raise ValueError(f"Branch does not exist: {branch_name}")

    state["current_branch"] = branch_name

def stage_files(state: dict[str, Any], files: list[str]) -> None:
    for file in files:
        if file not in state["working_tree"]:
            raise ValueError(f"Unknown file: {file}")

    for file in files:
        if file not in state["staged_files"]:
            state["staged_files"].append(file)

        state["working_tree"][file] = "modified_staged"


def unstage_files(state: dict[str, Any], files: list[str]) -> None:
    for file in files:
        if file not in state["staged_files"]:
            raise ValueError(f"File is not staged: {file}")

    for file in set(files):
        state["staged_files"].remove(file)
        state["working_tree"][file] = "modified_unstaged"


def commit_changes(state: dict[str, Any], message: str) -> None:
    if not message.strip():
        raise ValueError("Commit message is required.")

    if not state["staged_files"]:
        raise ValueError("No staged files to commit.")

    files = list(state["staged_files"])

    state["commits"].append({
        "branch": state["current_branch"],
        "message": message.strip(),
        "files": files,
    })

    for file in files:
        del state["working_tree"][file]

    state["staged_files"].clear()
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
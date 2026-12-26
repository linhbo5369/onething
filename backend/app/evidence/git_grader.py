from typing import Any

from app.schemas.evidence import Challenge


def grade_git(
    state: dict[str, Any],
    challenge: Challenge,
) -> list[dict[str, Any]]:
    if challenge.type != "git":
        raise ValueError("A Git challenge is required.")

    results = []

    for criterion in challenge.success_criteria:
        expected = criterion.expected

        if criterion.check_type == "current_branch":
            passed = state["current_branch"] == expected["branch"]

        elif criterion.check_type == "commit_files":
            expected_files = set(expected["files"])

            commits = [
                commit for commit in state["commits"]
                if commit["branch"] == state["current_branch"]
            ]

            committed_files = {
                file
                for commit in commits
                for file in commit["files"]
            }

            if expected.get("exact_match", False):
                passed = committed_files == expected_files
            else:
                passed = expected_files.issubset(committed_files)

        elif criterion.check_type == "working_tree":
            passed = (
                state["working_tree"].get(expected["file"])
                == expected["status"]
            )

        else:
            raise ValueError(
                f"Unsupported check type: {criterion.check_type}"
            )

        results.append({
            "criterion_id": criterion.criterion_id,
            "passed": passed,
            "feedback": (
                "Criterion satisfied."
                if passed
                else "Criterion not satisfied."
            ),
        })

    return results
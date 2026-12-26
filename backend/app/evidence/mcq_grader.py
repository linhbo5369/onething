from collections.abc import Collection


def grade_mcq(
    *,
    selected_option_id: str | None,
    correct_option_id: str | None,
    option_ids: Collection[str],
) -> bool:
    if not correct_option_id or correct_option_id not in option_ids:
        raise ValueError("The MCQ answer key is missing or invalid.")

    if not selected_option_id or selected_option_id not in option_ids:
        raise ValueError("Select a valid option before submitting.")

    return selected_option_id == correct_option_id
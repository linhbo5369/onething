import pytest

from app.evidence.mcq_grader import grade_mcq


@pytest.mark.parametrize(
    ("selected", "expected"),
    [("B", True), ("A", False)],
)
def test_grades_valid_selection(selected, expected):
    result = grade_mcq(
        selected_option_id=selected,
        correct_option_id="B",
        option_ids=["A", "B"],
    )
    assert result is expected


@pytest.mark.parametrize(
    ("selected", "correct", "error"),
    [("Z", "B", "Select a valid option"), ("A", None, "answer key")],
)
def test_invalid_data_cannot_be_graded(selected, correct, error):
    with pytest.raises(ValueError, match=error):
        grade_mcq(
            selected_option_id=selected,
            correct_option_id=correct,
            option_ids=["A", "B"],
        )
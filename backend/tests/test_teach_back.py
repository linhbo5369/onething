import pytest

from app.evidence.teach_back import (
    CriterionResult,
    InvalidEvaluationError,
    TeachBackEvaluation,
    validate_evaluation,
)
from app.schemas.common import SuccessCriterion


def make_criterion(criterion_id):
    return SuccessCriterion(
        criterion_id=criterion_id,
        description=f"Criterion {criterion_id}",
        check_type="manual",
        expected={},
    )


def make_result(criterion_id, passed=True, feedback="Feedback"):
    return CriterionResult(
        criterion_id=criterion_id,
        passed=passed,
        feedback=feedback,
    )


def test_reorders_results_and_preserves_failed_result():
    criteria = [make_criterion("first"), make_criterion("second")]
    evaluation = TeachBackEvaluation(
        results=[
            make_result("second", passed=False),
            make_result("first"),
        ]
    )

    validated = validate_evaluation(criteria, evaluation)

    assert [result.criterion_id for result in validated] == ["first", "second"]
    assert validated[1].passed is False


def test_rejects_missing_result():
    criteria = [make_criterion("first"), make_criterion("second")]
    evaluation = TeachBackEvaluation(results=[make_result("first")])

    with pytest.raises(InvalidEvaluationError):
        validate_evaluation(criteria, evaluation)


def test_rejects_extra_result():
    criteria = [make_criterion("first")]
    evaluation = TeachBackEvaluation(
        results=[make_result("first"), make_result("extra")]
    )

    with pytest.raises(InvalidEvaluationError):
        validate_evaluation(criteria, evaluation)


def test_rejects_duplicate_result_ids():
    criteria = [make_criterion("first")]
    evaluation = TeachBackEvaluation(
        results=[make_result("first"), make_result("first")]
    )

    with pytest.raises(InvalidEvaluationError):
        validate_evaluation(criteria, evaluation)


def test_rejects_blank_feedback():
    criteria = [make_criterion("first")]
    evaluation = TeachBackEvaluation(
        results=[make_result("first", feedback="  \t\n")]
    )

    with pytest.raises(InvalidEvaluationError):
        validate_evaluation(criteria, evaluation)

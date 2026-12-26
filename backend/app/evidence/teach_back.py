from pydantic import BaseModel, StrictBool

from app.schemas.common import SuccessCriterion


class CriterionResult(BaseModel):
    criterion_id: str
    passed: StrictBool
    feedback: str


class TeachBackEvaluation(BaseModel):
    results: list[CriterionResult]


class InvalidEvaluationError(ValueError):
    pass


def validate_evaluation(
    criteria: list[SuccessCriterion],
    evaluation: TeachBackEvaluation,
) -> list[CriterionResult]:
    expected_ids = [criterion.criterion_id for criterion in criteria]
    if not expected_ids or len(set(expected_ids)) != len(expected_ids):
        raise InvalidEvaluationError("The stored rubric is empty or has duplicate IDs.")

    results_by_id = {}
    for result in evaluation.results:
        if result.criterion_id in results_by_id:
            raise InvalidEvaluationError("The evaluation contains a duplicate criterion ID.")
        if not result.feedback.strip():
            raise InvalidEvaluationError("The evaluation contains empty feedback.")
        results_by_id[result.criterion_id] = result

    if set(results_by_id) != set(expected_ids):
        raise InvalidEvaluationError("The evaluation does not match the stored rubric.")

    return [results_by_id[criterion_id] for criterion_id in expected_ids]
import type { Evidence, SuccessCriterion } from '../../shared/api/types'

type ProofCriterion = Pick<
    SuccessCriterion,
    'criterion_id' | 'description' | 'required'
>

export function buildProofRows(
    criteria: readonly ProofCriterion[],
    evidence: readonly Evidence[],
) {
    const evidenceByCriterion = new Map(
        evidence.map(item => [item.criterion_id, item] as const),
    )

    return criteria.map(({ criterion_id, description, required }) => ({
        criterion_id,
        description,
        required,
        evidence: evidenceByCriterion.get(criterion_id) ?? null,
    }))
}
import { expect, it } from 'vitest'
import type { Evidence } from '../../shared/api/types'
import { buildProofRows } from './buildProofRows'

it('matches evidence by ID and keeps ungraded criteria distinct from failed ones', () => {
    const criteria = [
        { criterion_id: 'explain', description: 'Explain the idea', required: true },
        { criterion_id: 'apply', description: 'Apply the idea', required: true },
        { criterion_id: 'reflect', description: 'Give another example', required: false },
    ]

    const applied: Evidence = {
        evidence_id: 'e-apply',
        session_id: 'session-1',
        challenge_id: 'challenge-1',
        goal_version: 1,
        criterion_id: 'apply',
        passed: false,
        feedback: 'The example needs one more step.',
        assisted: true,
        created_at: '2026-12-26T04:00:00Z',
    }

    const explained: Evidence = {
        ...applied,
        evidence_id: 'e-explain',
        criterion_id: 'explain',
        passed: true,
        feedback: 'Clear explanation.',
        assisted: false,
    }

    const rows = buildProofRows(criteria, [applied, explained])

    expect(rows).toEqual([
        { ...criteria[0], evidence: explained },
        { ...criteria[1], evidence: applied },
        { ...criteria[2], evidence: null },
    ])
})
import { act, cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiRequestError } from '../../shared/api/client'
import type {
    LearningSession,
    ProofOfLearning,
} from '../../shared/api/types'
import { getLearningSession } from '../learning/learningApi'
import { getProofRecord } from './evidenceApi'
import { ProofDetails, ProofRecordView } from './ProofRecordView'

vi.mock('./evidenceApi', () => ({
    getProofRecord: vi.fn(),
}))

vi.mock('../learning/learningApi', () => ({
    getLearningSession: vi.fn(),
}))

const proof: ProofOfLearning = {
    record_id: 'record-1',
    session_id: 'session-1',
    goal_version: 1,
    challenge_id: 'mcq-fifo',
    agreed_goal: 'Identify the data structure that follows FIFO.',
    status: 'passed',
    created_at: '2026-12-26T04:00:00Z',
    evidence: [{
        evidence_id: 'evidence-1',
        session_id: 'session-1',
        challenge_id: 'mcq-fifo',
        goal_version: 1,
        criterion_id: 'fifo',
        passed: true,
        feedback: 'You correctly selected Queue.',
        assisted: false,
        created_at: '2026-12-26T04:00:00Z',
    }],
}

const contract = {
    session_id: 'session-1',
    challenge_id: 'mcq-fifo',
    goal_version: 1,
    success_criteria: [{
        criterion_id: 'fifo',
        description: 'Recognize FIFO behavior.',
        required: true,
    }],
}

const session: LearningSession = {
    session_id: 'session-1',
    contract: {
        contract_id: 'contract-1',
        contract_version: 1,
        goal_version: 1,
        topic: 'Data structures',
        agreed_goal: proof.agreed_goal,
        time_budget_minutes: 20,
        assessment_reserve_minutes: 5,
        required_node_ids: [],
        challenge_id: 'mcq-fifo',
        success_criteria: contract.success_criteria,
    },
    graph: {
        contract_id: 'contract-1',
        goal_version: 1,
        graph_version: 1,
        nodes: [],
    },
    challenge: {
        challenge_id: 'mcq-fifo',
        type: 'mcq',
        title: 'FIFO assessment',
        instructions: 'Select the correct answer.',
        success_criteria: contract.success_criteria,
        mcq: {
            question: 'Which structure follows FIFO?',
            options: [
                { option_id: 'stack', text: 'Stack' },
                { option_id: 'queue', text: 'Queue' },
            ],
        },
    },
    source: 'fixture',
    status: 'completed',
    started_at: '2026-12-26T03:40:00Z',
    deadline_at: '2026-12-26T04:00:00Z',
    remaining_seconds: 0,
    current_node_id: null,
    evidence_ids: ['evidence-1'],
}

afterEach(() => {
    cleanup()
    vi.resetAllMocks()
})

describe('ProofRecordView', () => {
    it('loads a record and displays its goal, criterion and feedback', async () => {
        vi.mocked(getProofRecord).mockResolvedValue(proof)

        render(<ProofRecordView recordId="record-1" contract={contract} />)

        expect(screen.getByRole('status').textContent).toBe('Loading proof…')
        expect(await screen.findByRole('heading', { name: proof.agreed_goal })).toBeTruthy()
        expect(screen.getByText('Outcome: Passed')).toBeTruthy()
        expect(screen.getByText('Recognize FIFO behavior.')).toBeTruthy()
        expect(screen.getByText('You correctly selected Queue.')).toBeTruthy()
        expect(getProofRecord).toHaveBeenCalledWith('record-1', expect.any(AbortSignal))
    })

    it('replaces the loading message with an alert when the record is missing', async () => {
        vi.mocked(getProofRecord).mockRejectedValue(
            new ApiRequestError('Proof record not found.', 'record_not_found', 404),
        )

        render(<ProofRecordView recordId="missing-record" />)

        const alert = await screen.findByRole('alert')
        expect(alert.textContent).toBe('This proof record could not be found.')
        expect(screen.queryByRole('status')).toBeNull()
    })

    it('keeps the saved evidence when a newer goal reuses the criterion ID', async () => {
        vi.mocked(getProofRecord).mockResolvedValue(proof)

        const newerContract = {
            ...contract,
            goal_version: 2,
            success_criteria: [{
                criterion_id: 'fifo',
                description: 'Implement a queue using two stacks.',
                required: true,
            }],
        }

        render(<ProofRecordView recordId="record-1" contract={newerContract} />)

        expect(await screen.findByText('You correctly selected Queue.')).toBeTruthy()
        expect(screen.getByRole('heading', { name: proof.agreed_goal })).toBeTruthy()
        expect(screen.getByText('Criterion 1')).toBeTruthy()
        expect(screen.queryByText('Implement a queue using two stacks.')).toBeNull()
    })
})

describe('ProofDetails', () => {
    it('displays statistics derived from recorded evidence', () => {
        render(
            <ProofDetails
                proof={proof}
                contract={contract}
            />,
        )

        expect(screen.getByText('Criteria achieved')).toBeTruthy()
        expect(screen.getByText('1/1')).toBeTruthy()
        expect(screen.getByText('Evidence records')).toBeTruthy()
        expect(screen.getByText('Goal version')).toBeTruthy()
        expect(screen.getByText('Assisted evidence: 0')).toBeTruthy()
        expect(screen.getByText('No assistance recorded')).toBeTruthy()
    })

    it('does not count missing evidence as an achieved criterion', () => {
        const partialProof: ProofOfLearning = {
            ...proof,
            status: 'partial',
        }

        const extendedContract = {
            ...contract,
            success_criteria: [
                ...contract.success_criteria,
                {
                    criterion_id: 'queue_usage',
                    description: 'Explain a queue use case.',
                    required: true,
                },
            ],
        }

        render(
            <ProofDetails
                proof={partialProof}
                contract={extendedContract}
            />,
        )

        expect(
            screen.getByText('Outcome: Partially achieved'),
        ).toBeTruthy()

        expect(screen.getByText('1/2')).toBeTruthy()
        expect(screen.getByText('Explain a queue use case.')).toBeTruthy()
        expect(screen.getByText('No evidence recorded')).toBeTruthy()
    })

    it('displays failed and assisted evidence accurately', () => {
        const failedProof: ProofOfLearning = {
            ...proof,
            status: 'not_yet',
            evidence: [
                {
                    ...proof.evidence[0],
                    passed: false,
                    assisted: true,
                    feedback: 'Review the FIFO principle.',
                },
            ],
        }

        render(
            <ProofDetails
                proof={failedProof}
                contract={contract}
            />,
        )

        expect(
            screen.getByText('Outcome: Not yet achieved'),
        ).toBeTruthy()

        expect(screen.getByText('0/1')).toBeTruthy()
        expect(screen.getByText('Not yet achieved')).toBeTruthy()
        expect(screen.getByText('Assisted evidence: 1')).toBeTruthy()
        expect(screen.getByText('Completed with a hint')).toBeTruthy()
        expect(screen.getByText('Review the FIFO principle.')).toBeTruthy()
    })

    it('uses recorded criteria when no matching contract is available', () => {
        render(<ProofDetails proof={proof} />)

        expect(
            screen.getByText('Recorded criteria achieved'),
        ).toBeTruthy()

        expect(screen.getByText('1/1')).toBeTruthy()
        expect(screen.getByText('Criterion 1')).toBeTruthy()
        expect(screen.getByText('You correctly selected Queue.')).toBeTruthy()
        
        expect(
            screen.queryByText('Recognize FIFO behavior.'),
        ).toBeNull()
    })
})

describe('Proof criterion resolution', () => {
    it('loads criterion descriptions when no contract prop is provided', async () => {
        vi.mocked(getProofRecord).mockResolvedValue(proof)
        vi.mocked(getLearningSession).mockResolvedValue(session)

        render(<ProofRecordView recordId="record-1" />)

        expect(
            await screen.findByText('Recognize FIFO behavior.'),
        ).toBeTruthy()

        expect(getLearningSession).toHaveBeenCalledWith(
            'session-1',
            expect.any(AbortSignal),
        )

        expect(screen.queryByText('Criterion 1')).toBeNull()
        expect(screen.queryByText('fifo')).toBeNull()
    })

    it('preserves the proof when session lookup fails', async () => {
        vi.mocked(getProofRecord).mockResolvedValue(proof)

        vi.mocked(getLearningSession).mockRejectedValue(
            new ApiRequestError(
                'Session not found.',
                'SESSION_NOT_FOUND',
                404,
            ),
        )

        await act(async () => {
            render(<ProofRecordView recordId="record-1" />)
        })

        expect(
            await screen.findByText('You correctly selected Queue.'),
        ).toBeTruthy()

        expect(screen.getByText('Criterion 1')).toBeTruthy()
        expect(screen.getByText('Outcome: Passed')).toBeTruthy()
        expect(screen.queryByRole('alert')).toBeNull()
    })

    it.each([
        [
            'session',
            {
                ...session,
                session_id: 'different-session',
            },
        ],
        [
            'challenge',
            {
                ...session,
                challenge: {
                    ...session.challenge,
                    challenge_id: 'different-challenge',
                },
            },
        ],
        [
            'goal version',
            {
                ...session,
                contract: {
                    ...session.contract,
                    goal_version: 2,
                },
            },
        ],
    ] as const)(
        'does not use criterion descriptions from a mismatched %s',
        async (_field, mismatchedSession) => {
            vi.mocked(getProofRecord).mockResolvedValue(proof)

            vi.mocked(getLearningSession).mockResolvedValue(
                mismatchedSession,
            )

            await act(async () => {
                render(<ProofRecordView recordId="record-1" />)
            })

            expect(
                await screen.findByText('Criterion 1'),
            ).toBeTruthy()

            expect(
                screen.getByText('You correctly selected Queue.'),
            ).toBeTruthy()

            expect(
                screen.queryByText('Recognize FIFO behavior.'),
            ).toBeNull()
        },
    )
})
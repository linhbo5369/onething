import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiRequestError } from '../../shared/api/client'
import type { ProofOfLearning } from '../../shared/api/types'
import { getProofRecord } from './evidenceApi'
import { ProofRecordView } from './ProofRecordView'

vi.mock('./evidenceApi', () => ({
    getProofRecord: vi.fn(),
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
        expect(screen.getByText('fifo')).toBeTruthy()
        expect(screen.queryByText('Implement a queue using two stacks.')).toBeNull()
    })
})

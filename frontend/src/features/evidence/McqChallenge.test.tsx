import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { ApiRequestError } from '../../shared/api/client'
import type { ProofOfLearning } from '../../shared/api/types'
import { submitMcq } from './evidenceApi'
import { McqChallenge } from './McqChallenge'

vi.mock('./evidenceApi', () => ({
    submitMcq: vi.fn(),
    getProofRecord: vi.fn(),
}))

const props = {
    sessionId: 'session-1',
    challengeId: 'mcq-fifo',
    goalVersion: 1,
    question: 'Which data structure follows FIFO?',
    options: [
        { option_id: 'a', text: 'Stack' },
        { option_id: 'b', text: 'Queue' },
    ],
    criteria: [{
        criterion_id: 'fifo',
        description: 'Identify FIFO behavior.',
        required: true,
    }],
}

const proof: ProofOfLearning = {
    record_id: 'record-1',
    session_id: props.sessionId,
    challenge_id: props.challengeId,
    goal_version: props.goalVersion,
    agreed_goal: 'Identify a FIFO data structure.',
    status: 'passed',
    created_at: '2026-12-26T06:00:00Z',
    evidence: [{
        evidence_id: 'evidence-1',
        session_id: props.sessionId,
        challenge_id: props.challengeId,
        goal_version: props.goalVersion,
        criterion_id: 'fifo',
        passed: true,
        feedback: 'Queue follows FIFO.',
        assisted: false,
        created_at: '2026-12-26T06:00:00Z',
    }],
}

afterEach(() => {
    cleanup()
    vi.resetAllMocks()
})

it('submits the selected option ID and displays the returned proof', async () => {
    vi.mocked(submitMcq).mockResolvedValue(proof)
    render(<McqChallenge {...props} />)

    const submit = screen.getByRole<HTMLButtonElement>('button', {
        name: 'Finish & View Proof',
    })
    expect(submit.disabled).toBe(true)

    fireEvent.click(screen.getByRole('radio', { name: 'Queue' }))
    expect(submit.disabled).toBe(false)
    fireEvent.click(submit)

    expect(submitMcq).toHaveBeenCalledTimes(1)
    expect(submitMcq).toHaveBeenCalledWith({
        session_id: 'session-1',
        challenge_id: 'mcq-fifo',
        goal_version: 1,
        selected_option_id: 'b',
    })

    expect(await screen.findByRole('heading', { name: proof.agreed_goal })).toBeTruthy()
    expect(screen.getByText('Identify FIFO behavior.')).toBeTruthy()
    expect(screen.getByText('Queue follows FIFO.')).toBeTruthy()
})

it('locks a stale submission and clears the selection for the new goal', async () => {
    vi.mocked(submitMcq).mockRejectedValue(
        new ApiRequestError('The goal changed.', 'CHALLENGE_MISMATCH', 409),
    )
    const view = render(<McqChallenge {...props} />)

    fireEvent.click(screen.getByRole('radio', { name: 'Queue' }))
    fireEvent.click(screen.getByRole('button', { name: 'Finish & View Proof' }))

    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('Reopen the current challenge')
    expect(screen.getByRole<HTMLButtonElement>('button').disabled).toBe(true)

    view.rerender(<McqChallenge {...props} goalVersion={2} />)

    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.getByRole<HTMLInputElement>('radio', { name: 'Queue' }).checked).toBe(false)
    expect(screen.getByRole<HTMLButtonElement>('button').disabled).toBe(true)

    fireEvent.click(screen.getByRole('radio', { name: 'Stack' }))
    expect(screen.getByRole<HTMLButtonElement>('button').disabled).toBe(false)
})

it('calls onAssessed once for every successful proof status', async () => {
    const onAssessed = vi.fn()

    for (const status of ['passed', 'partial', 'not_yet'] as const) {
        const result = { ...proof, status }
        vi.mocked(submitMcq).mockResolvedValue(result)
        render(<McqChallenge {...props} onAssessed={onAssessed} />)

        fireEvent.click(screen.getByRole('radio', { name: 'Queue' }))
        fireEvent.click(screen.getByRole('button', { name: 'Finish & View Proof' }))

        await screen.findByRole('heading', { name: proof.agreed_goal })
        expect(onAssessed).toHaveBeenCalledTimes(1)
        expect(onAssessed).toHaveBeenLastCalledWith(result)
        cleanup()
        onAssessed.mockClear()
    }
})

it('ignores callback exceptions and supports assessment without a callback', async () => {
    vi.mocked(submitMcq).mockResolvedValue(proof)
    const onAssessed = vi.fn(() => {
        throw new Error('consumer callback failed')
    })

    render(<McqChallenge {...props} onAssessed={onAssessed} />)
    fireEvent.click(screen.getByRole('radio', { name: 'Queue' }))
    fireEvent.click(screen.getByRole('button', { name: 'Finish & View Proof' }))

    expect(await screen.findByRole('heading', { name: proof.agreed_goal })).toBeTruthy()
    expect(onAssessed).toHaveBeenCalledTimes(1)
    expect(screen.queryByRole('alert')).toBeNull()
    cleanup()

    render(<McqChallenge {...props} />)
    fireEvent.click(screen.getByRole('radio', { name: 'Queue' }))
    fireEvent.click(screen.getByRole('button', { name: 'Finish & View Proof' }))
    expect(await screen.findByRole('heading', { name: proof.agreed_goal })).toBeTruthy()
})

it('does not call onAssessed when the assessment API rejects', async () => {
    vi.mocked(submitMcq).mockRejectedValue(
        new ApiRequestError('Assessment rejected.', 'invalid_answer', 422),
    )
    const onAssessed = vi.fn()
    render(<McqChallenge {...props} onAssessed={onAssessed} />)

    fireEvent.click(screen.getByRole('radio', { name: 'Queue' }))
    fireEvent.click(screen.getByRole('button', { name: 'Finish & View Proof' }))

    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(onAssessed).not.toHaveBeenCalled()
})

it('locks a STALE_GOAL_VERSION response', async () => {
    vi.mocked(submitMcq).mockRejectedValue(
        new ApiRequestError('Goal version changed.', 'STALE_GOAL_VERSION', 409),
    )
    render(<McqChallenge {...props} />)

    fireEvent.click(screen.getByRole('radio', { name: 'Queue' }))
    fireEvent.click(screen.getByRole('button', { name: 'Finish & View Proof' }))

    expect((await screen.findByRole('alert')).textContent).toContain(
        'Reopen the current challenge',
    )
    expect(screen.getByRole('radio', { name: 'Queue' }).closest('fieldset'))
        .toHaveProperty('disabled', true)
})

it('allows MCQ submission retry after SESSION_NOT_ACTIVE', async () => {
    vi.mocked(submitMcq)
        .mockRejectedValueOnce(new ApiRequestError(
            'Session is not active.',
            'SESSION_NOT_ACTIVE',
            409,
        ))
        .mockResolvedValueOnce(proof)
    render(<McqChallenge {...props} />)

    fireEvent.click(screen.getByRole('radio', { name: 'Queue' }))
    fireEvent.click(screen.getByRole('button', { name: 'Finish & View Proof' }))

    expect((await screen.findByRole('alert')).textContent).toContain(
        'Session is not active.',
    )
    expect(screen.getByRole('radio', { name: 'Queue' }).closest('fieldset'))
        .toHaveProperty('disabled', false)

    fireEvent.click(screen.getByRole('button', { name: 'Finish & View Proof' }))
    expect(await screen.findByRole('heading', { name: proof.agreed_goal }))
        .toBeTruthy()
    expect(submitMcq).toHaveBeenCalledTimes(2)
})

it('does not lock an unrelated 409 response', async () => {
    vi.mocked(submitMcq).mockRejectedValue(
        new ApiRequestError('Other conflict.', 'other_conflict', 409),
    )
    render(<McqChallenge {...props} />)

    fireEvent.click(screen.getByRole('radio', { name: 'Queue' }))
    fireEvent.click(screen.getByRole('button', { name: 'Finish & View Proof' }))

    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(screen.getByRole('radio', { name: 'Queue' }).closest('fieldset'))
        .toHaveProperty('disabled', false)
})

it('displays proof feedback even when the selected answer is incorrect', async () => {
    const failedProof: ProofOfLearning = {
        ...proof,
        status: 'not_yet',
        evidence: [
            {
                ...proof.evidence[0],
                passed: false,
                feedback: 'Stack follows LIFO, not FIFO.',
            },
        ],
    }

    vi.mocked(submitMcq).mockResolvedValue(failedProof)

    render(<McqChallenge {...props} />)

    fireEvent.click(
        screen.getByRole('radio', { name: 'Stack' }),
    )

    fireEvent.click(
        screen.getByRole('button', { name: 'Finish & View Proof' }),
    )

    expect(submitMcq).toHaveBeenCalledWith({
        session_id: 'session-1',
        challenge_id: 'mcq-fifo',
        goal_version: 1,
        selected_option_id: 'a',
    })

    expect(
        await screen.findByText('Stack follows LIFO, not FIFO.'),
    ).toBeTruthy()
})

it('does not display proof when the API rejects an invalid answer', async () => {
    vi.mocked(submitMcq).mockRejectedValue(
        new ApiRequestError(
            'Invalid selected option.',
            'invalid_answer',
            422,
        ),
    )

    render(<McqChallenge {...props} />)

    fireEvent.click(
        screen.getByRole('radio', { name: 'Queue' }),
    )

    fireEvent.click(
        screen.getByRole('button', { name: 'Finish & View Proof' }),
    )

    expect(
        await screen.findByRole('alert'),
    ).toBeTruthy()

    expect(
        screen.queryByRole('heading', {
            name: proof.agreed_goal,
        }),
    ).toBeNull()

    expect(submitMcq).toHaveBeenCalledTimes(1)
})

it('allows changing the selected answer before submission', async () => {
    vi.mocked(submitMcq).mockResolvedValue(proof)

    render(<McqChallenge {...props} />)

    const stack = screen.getByRole<HTMLInputElement>(
        'radio',
        { name: 'Stack' },
    )

    const queue = screen.getByRole<HTMLInputElement>(
        'radio',
        { name: 'Queue' },
    )

    const submit = screen.getByRole<HTMLButtonElement>(
        'button',
        { name: 'Finish & View Proof' },
    )

    expect(submit.disabled).toBe(true)
    expect(stack.checked).toBe(false)
    expect(queue.checked).toBe(false)

    fireEvent.click(stack)

    expect(stack.checked).toBe(true)
    expect(queue.checked).toBe(false)
    expect(submit.disabled).toBe(false)

    fireEvent.click(queue)

    expect(stack.checked).toBe(false)
    expect(queue.checked).toBe(true)

    expect(submitMcq).not.toHaveBeenCalled()

    fireEvent.click(submit)

    expect(submitMcq).toHaveBeenCalledTimes(1)

    expect(submitMcq).toHaveBeenCalledWith({
        session_id: props.sessionId,
        challenge_id: props.challengeId,
        goal_version: props.goalVersion,
        selected_option_id: 'b',
    })

    expect(
        await screen.findByRole('heading', {
            name: proof.agreed_goal,
        }),
    ).toBeTruthy()
})

it.each(['not_yet', 'partial'] as const)(
    'allows retry after %s and completes after a correct answer',
    async (status) => {
        const failedProof: ProofOfLearning = {
            ...proof,
            record_id: 'record-failed',
            status,
            evidence: [
                {
                    ...proof.evidence[0],
                    evidence_id: 'evidence-failed',
                    passed: false,
                    feedback: 'Stack follows LIFO, not FIFO.',
                },
            ],
        }

        const onAssessed = vi.fn()

        vi.mocked(submitMcq)
            .mockResolvedValueOnce(failedProof)
            .mockResolvedValueOnce(proof)

        render(
            <McqChallenge
                {...props}
                onAssessed={onAssessed}
            />,
        )

        fireEvent.click(
            screen.getByRole('radio', {
                name: 'Stack',
            }),
        )

        fireEvent.click(
            screen.getByRole('button', {
                name: 'Finish & View Proof',
            }),
        )

        expect(
            await screen.findByText(
                'Stack follows LIFO, not FIFO.',
            ),
        ).toBeTruthy()

        expect(submitMcq).toHaveBeenCalledTimes(1)

        expect(submitMcq).toHaveBeenNthCalledWith(1, {
            session_id: props.sessionId,
            challenge_id: props.challengeId,
            goal_version: props.goalVersion,
            selected_option_id: 'a',
        })

        expect(onAssessed).toHaveBeenCalledTimes(1)

        expect(onAssessed).toHaveBeenNthCalledWith(
            1,
            failedProof,
        )

        const retry = screen.getByRole('button', {
            name: 'Try again',
        })

        fireEvent.click(retry)

        expect(
            screen.queryByText(
                'Stack follows LIFO, not FIFO.',
            ),
        ).toBeNull()

        expect(
            screen.queryByRole('alert'),
        ).toBeNull()

        const stack = screen.getByRole<HTMLInputElement>(
            'radio',
            { name: 'Stack' },
        )

        const queue = screen.getByRole<HTMLInputElement>(
            'radio',
            { name: 'Queue' },
        )

        const submit = screen.getByRole<HTMLButtonElement>(
            'button',
            { name: 'Finish & View Proof' },
        )

        expect(stack.checked).toBe(false)
        expect(queue.checked).toBe(false)
        expect(submit.disabled).toBe(true)

        expect(submitMcq).toHaveBeenCalledTimes(1)
        expect(onAssessed).toHaveBeenCalledTimes(1)

        fireEvent.click(queue)

        expect(queue.checked).toBe(true)
        expect(submit.disabled).toBe(false)

        fireEvent.click(submit)

        expect(
            await screen.findByText(
                'Queue follows FIFO.',
            ),
        ).toBeTruthy()

        expect(
            screen.getByText('Outcome: Passed'),
        ).toBeTruthy()

        expect(
            screen.queryByRole('button', {
                name: 'Try again',
            }),
        ).toBeNull()

        expect(submitMcq).toHaveBeenCalledTimes(2)

        expect(submitMcq).toHaveBeenNthCalledWith(2, {
            session_id: props.sessionId,
            challenge_id: props.challengeId,
            goal_version: props.goalVersion,
            selected_option_id: 'b',
        })

        expect(onAssessed).toHaveBeenCalledTimes(2)

        expect(onAssessed).toHaveBeenNthCalledWith(
            2,
            proof,
        )
    },
)
import {
    cleanup,
    fireEvent,
    render,
    screen,
    waitFor,
} from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { GitSandbox } from './GitSandbox'
import { submitGitAction, type GitState } from './gitApi'
import { submitGitAssessment } from './evidenceApi'
import { ApiRequestError } from '../../shared/api/client'

vi.mock('./gitApi', () => ({
    submitGitAction: vi.fn(),
}))

vi.mock('./evidenceApi', () => ({
    submitGitAssessment: vi.fn(),
}))

const props = {
    sessionId: 'session-1',
    challengeId: 'git_selective_commit',
    goalVersion: 1,
}

const initialState: GitState = {
    current_branch: 'main',
    branches: ['main'],
    working_tree: {
        'README.md': 'modified_unstaged',
        'notes.txt': 'modified_unstaged',
    },
    staged_files: [],
    commits: [],
}

function response(state: GitState = initialState) {
    return {
        session_id: props.sessionId,
        challenge_id: props.challengeId,
        goal_version: props.goalVersion,
        accepted: true,
        message: 'Git action applied.',
        state,
    }
}

afterEach(() => {
    cleanup()
    vi.resetAllMocks()
})

it('loads the initial sandbox state', async () => {
    vi.mocked(submitGitAction).mockResolvedValue(response())

    render(<GitSandbox {...props} />)

    expect(
        await screen.findByText((_, element) =>
            element?.tagName === 'P' &&
            /^Current branch:\s*main$/.test(element.textContent?.trim() ?? '')
        ),
    ).toBeTruthy()

    expect(submitGitAction).toHaveBeenCalledWith(
        'session-1',
        {
            challenge_id: 'git_selective_commit',
            goal_version: 1,
            action: 'status',
            arguments: {},
        },
    )
})

it('creates a branch and displays the updated state', async () => {
    vi.mocked(submitGitAction)
        .mockResolvedValueOnce(response())
        .mockResolvedValueOnce(response({
            ...initialState,
            branches: ['main', 'feature/docs'],
        }))

    render(<GitSandbox {...props} />)

    await screen.findByText((_, element) =>
        element?.tagName === 'P' &&
        /^Current branch:\s*main$/.test(element.textContent?.trim() ?? '')
    )

    fireEvent.change(
        screen.getByRole('textbox', { name: 'New branch name' }),
        { target: { value: 'feature/docs' } },
    )

    fireEvent.click(
        screen.getByRole('button', { name: 'Create branch' }),
    )

    expect(await screen.findByRole('button', {
        name: 'Switch to feature/docs',
    })).toBeTruthy()

    expect(submitGitAction).toHaveBeenLastCalledWith(
        'session-1',
        {
            challenge_id: 'git_selective_commit',
            goal_version: 1,
            action: 'create_branch',
            arguments: { branch_name: 'feature/docs' },
        },
    )
})

it('stages a file using the server response', async () => {
    vi.mocked(submitGitAction)
        .mockResolvedValueOnce(response())
        .mockResolvedValueOnce(response({
            ...initialState,
            staged_files: ['README.md'],
            working_tree: {
                ...initialState.working_tree,
                'README.md': 'modified_staged',
            },
        }))

    render(<GitSandbox {...props} />)

    fireEvent.click(await screen.findByRole('button', {
        name: 'Stage README.md',
    }))

    expect(await screen.findByRole('button', {
        name: 'Unstage README.md',
    })).toBeTruthy()

    expect(screen.queryByRole('button', {
        name: /^Stage README\.md$/,
    })).toBeNull()
})

it('preserves displayed state when an action fails', async () => {
    vi.mocked(submitGitAction)
        .mockResolvedValueOnce(response())
        .mockRejectedValueOnce(new ApiRequestError(
            'Git action could not be applied.',
            'invalid_action',
            400,
        ))

    render(<GitSandbox {...props} />)

    fireEvent.click(await screen.findByRole('button', {
        name: 'Stage README.md',
    }))

    expect(await screen.findByRole('alert')).toBeTruthy()

    expect(screen.getByRole('button', {
        name: /^Stage README\.md$/,
    })).toBeTruthy()

    expect(screen.queryByRole('button', {
        name: 'Unstage README.md',
    })).toBeNull()
})

it('submits assessment without client-side grading data', async () => {
    vi.mocked(submitGitAction).mockResolvedValue(response())

    vi.mocked(submitGitAssessment).mockResolvedValue({
        record_id: 'record-1',
        session_id: props.sessionId,
        challenge_id: props.challengeId,
        goal_version: 1,
        agreed_goal: 'Commit only README.md.',
        status: 'passed',
        created_at: '2026-12-26T00:00:00Z',
        evidence: [{
            evidence_id: 'evidence-1',
            session_id: props.sessionId,
            challenge_id: props.challengeId,
            goal_version: 1,
            criterion_id: 'readme_committed',
            passed: true,
            feedback: 'Criterion satisfied.',
            assisted: false,
            created_at: '2026-12-26T00:00:00Z',
        }],
    })

    render(<GitSandbox {...props} />)

    fireEvent.click(await screen.findByRole('button', {
        name: 'Finish & View Proof',
    }))

    expect(
        await screen.findByRole('heading', { name: 'Proof of learning' }),
    ).toBeTruthy()
    expect(screen.getByText('Outcome: Passed')).toBeTruthy()
    expect(screen.getByText('Criterion satisfied.')).toBeTruthy()

    expect(submitGitAssessment).toHaveBeenCalledWith({
        session_id: 'session-1',
        challenge_id: 'git_selective_commit',
        goal_version: 1,
    })
})

it('calls onAssessed once for every successful proof status', async () => {
    const onAssessed = vi.fn()
    const statuses = ['passed', 'partial', 'not_yet'] as const

    for (const status of statuses) {
        vi.mocked(submitGitAction).mockResolvedValue(response())
        const proof = {
            record_id: `record-${status}`,
            session_id: props.sessionId,
            challenge_id: props.challengeId,
            goal_version: props.goalVersion,
            agreed_goal: 'Commit only README.md.',
            status,
            created_at: '2026-12-26T00:00:00Z',
            evidence: [],
        }
        vi.mocked(submitGitAssessment).mockResolvedValue(proof)

        render(<GitSandbox {...props} onAssessed={onAssessed} />)
        fireEvent.click(await screen.findByRole('button', {
            name: 'Finish & View Proof',
        }))

        await waitFor(() => expect(onAssessed).toHaveBeenCalledTimes(1))
        expect(onAssessed).toHaveBeenLastCalledWith(proof)
        cleanup()
        onAssessed.mockClear()
    }
})

it('does not call onAssessed when assessment fails and works without the callback', async () => {
    vi.mocked(submitGitAction).mockResolvedValue(response())
    vi.mocked(submitGitAssessment).mockRejectedValue(
        new ApiRequestError('Assessment rejected.', 'invalid_assessment', 422),
    )
    const onAssessed = vi.fn()

    render(<GitSandbox {...props} onAssessed={onAssessed} />)
    fireEvent.click(await screen.findByRole('button', {
        name: 'Finish & View Proof',
    }))

    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(onAssessed).not.toHaveBeenCalled()
    cleanup()

    vi.mocked(submitGitAssessment).mockResolvedValue({
        record_id: 'record-no-callback',
        session_id: props.sessionId,
        challenge_id: props.challengeId,
        goal_version: props.goalVersion,
        agreed_goal: 'Commit only README.md.',
        status: 'partial',
        created_at: '2026-12-26T00:00:00Z',
        evidence: [],
    })

    render(<GitSandbox {...props} />)
    fireEvent.click(await screen.findByRole('button', {
        name: 'Finish & View Proof',
    }))
    expect(await screen.findByText('Outcome: Partially achieved')).toBeTruthy()
})

it('locks stale Git challenges and unlocks when any challenge version input changes', async () => {
    vi.mocked(submitGitAction).mockResolvedValue(response())
    vi.mocked(submitGitAssessment).mockRejectedValue(
        new ApiRequestError('Stale challenge.', 'STALE_GOAL_VERSION', 409),
    )
    const view = render(<GitSandbox {...props} />)

    fireEvent.click(await screen.findByRole('button', {
        name: 'Finish & View Proof',
    }))
    expect((await screen.findByRole('alert')).textContent).toContain(
        'Reopen the current challenge',
    )
    expect(screen.getByRole('button', { name: 'Finish & View Proof' }).closest('fieldset'))
        .toHaveProperty('disabled', true)

    view.rerender(<GitSandbox {...props} sessionId="session-2" />)
    expect((await screen.findByRole('button', { name: 'Finish & View Proof' })).closest('fieldset'))
        .toHaveProperty('disabled', false)
    view.rerender(<GitSandbox {...props} sessionId="session-2" challengeId="git-next" />)
    expect((await screen.findByRole('button', { name: 'Finish & View Proof' })).closest('fieldset'))
        .toHaveProperty('disabled', false)
    view.rerender(<GitSandbox {...props} sessionId="session-2" challengeId="git-next" goalVersion={2} />)
    expect((await screen.findByRole('button', { name: 'Finish & View Proof' })).closest('fieldset'))
        .toHaveProperty('disabled', false)
})

it('locks Git challenges for CHALLENGE_MISMATCH', async () => {
    vi.mocked(submitGitAction).mockResolvedValue(response())
    vi.mocked(submitGitAssessment).mockRejectedValue(
        new ApiRequestError('Challenge changed.', 'CHALLENGE_MISMATCH', 409),
    )

    render(<GitSandbox {...props} />)
    fireEvent.click(await screen.findByRole('button', {
        name: 'Finish & View Proof',
    }))

    expect((await screen.findByRole('alert')).textContent).toContain(
        'Reopen the current challenge',
    )
    expect(screen.getByRole('button', { name: 'Finish & View Proof' }).closest('fieldset'))
        .toHaveProperty('disabled', true)
})

it('allows Git assessment retry after SESSION_NOT_ACTIVE', async () => {
    vi.mocked(submitGitAction).mockResolvedValue(response())
    vi.mocked(submitGitAssessment)
        .mockRejectedValueOnce(new ApiRequestError(
            'Session is not active.',
            'SESSION_NOT_ACTIVE',
            409,
        ))
        .mockResolvedValueOnce({
            record_id: 'record-after-reactivation',
            session_id: props.sessionId,
            challenge_id: props.challengeId,
            goal_version: props.goalVersion,
            agreed_goal: 'Commit only README.md.',
            status: 'passed',
            created_at: '2026-12-26T00:00:00Z',
            evidence: [],
        })

    render(<GitSandbox {...props} />)
    fireEvent.click(await screen.findByRole('button', {
        name: 'Finish & View Proof',
    }))

    expect((await screen.findByRole('alert')).textContent).toContain(
        'Session is not active.',
    )
    expect(screen.getByRole('button', { name: 'Finish & View Proof' }).closest('fieldset'))
        .toHaveProperty('disabled', false)

    fireEvent.click(screen.getByRole('button', { name: 'Finish & View Proof' }))
    expect(await screen.findByRole('heading', { name: 'Proof of learning' }))
        .toBeTruthy()
    expect(submitGitAssessment).toHaveBeenCalledTimes(2)
})

it('does not lock Git interactions for unrelated conflicts', async () => {
    vi.mocked(submitGitAction)
        .mockResolvedValueOnce(response())
        .mockRejectedValueOnce(new ApiRequestError('Conflict.', 'other_conflict', 409))

    render(<GitSandbox {...props} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Stage README.md' }))

    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Stage README.md' }).closest('fieldset'))
        .toHaveProperty('disabled', false)
})

it('reloads sandbox when the goal version changes', async () => {
    vi.mocked(submitGitAction).mockResolvedValue(response())

    const { rerender } = render(<GitSandbox {...props} />)

    await screen.findByText((_, element) =>
        element?.tagName === 'P' &&
        /^Current branch:\s*main$/.test(element.textContent?.trim() ?? '')
    )

    rerender(<GitSandbox {...props} goalVersion={2} />)

    await waitFor(() => {
        expect(submitGitAction).toHaveBeenLastCalledWith(
            'session-1',
            {
                challenge_id: 'git_selective_commit',
                goal_version: 2,
                action: 'status',
                arguments: {},
            },
        )
    })
})

it('refreshes repository status without submitting assessment', async () => {
    vi.mocked(submitGitAction).mockResolvedValue(response())

    render(<GitSandbox {...props} />)

    fireEvent.click(await screen.findByRole('button', {
        name: 'Run Git Check',
    }))

    await waitFor(() => {
        expect(submitGitAction).toHaveBeenCalledTimes(2)

        expect(
            screen.getByRole('button', {
                name: 'Run Git Check',
            }).closest('fieldset'),
        ).toHaveProperty('disabled', false)
    })

    expect(submitGitAction).toHaveBeenLastCalledWith(
        props.sessionId,
        {
            challenge_id: props.challengeId,
            goal_version: props.goalVersion,
            action: 'status',
            arguments: {},
        },
    )

    expect(submitGitAssessment).not.toHaveBeenCalled()
})

it('preserves proof on status refresh and clears it after repository changes', async () => {
    const onAssessed = vi.fn()

    vi.mocked(submitGitAction)
        .mockResolvedValueOnce(response())
        .mockResolvedValueOnce(response())
        .mockResolvedValueOnce(response({
            ...initialState,
            staged_files: ['README.md'],
            working_tree: {
                ...initialState.working_tree,
                'README.md': 'modified_staged',
            },
        }))

    const proof = {
        record_id: 'record-partial-refresh',
        session_id: props.sessionId,
        challenge_id: props.challengeId,
        goal_version: props.goalVersion,
        agreed_goal: 'Commit only README.md.',
        status: 'partial' as const,
        created_at: '2026-12-26T00:00:00Z',
        evidence: [],
    }

    vi.mocked(submitGitAssessment).mockResolvedValue(proof)

    render(
        <GitSandbox
            {...props}
            onAssessed={onAssessed}
        />,
    )

    fireEvent.click(await screen.findByRole('button', {
        name: 'Finish & View Proof',
    }))

    expect(
        await screen.findByText('Outcome: Partially achieved'),
    ).toBeTruthy()

    expect(onAssessed).toHaveBeenCalledTimes(1)
    expect(onAssessed).toHaveBeenCalledWith(proof)

    fireEvent.click(screen.getByRole('button', {
        name: 'Run Git Check',
    }))

    await waitFor(() => {
        expect(submitGitAction).toHaveBeenCalledTimes(2)

        expect(
            screen.getByRole('button', {
                name: 'Run Git Check',
            }).closest('fieldset'),
        ).toHaveProperty('disabled', false)
    })

    expect(
        screen.getByText('Outcome: Partially achieved'),
    ).toBeTruthy()

    expect(submitGitAssessment).toHaveBeenCalledTimes(1)
    expect(onAssessed).toHaveBeenCalledTimes(1)

    fireEvent.click(screen.getByRole('button', {
        name: 'Stage README.md',
    }))

    expect(await screen.findByRole('button', {
        name: 'Unstage README.md',
    })).toBeTruthy()

    expect(
        screen.queryByRole('heading', {
            name: 'Proof of learning',
        }),
    ).toBeNull()

    expect(submitGitAction).toHaveBeenCalledTimes(3)

    expect(submitGitAction).toHaveBeenLastCalledWith(
        props.sessionId,
        {
            challenge_id: props.challengeId,
            goal_version: props.goalVersion,
            action: 'stage',
            arguments: {
                files: ['README.md'],
            },
        },
    )

    expect(submitGitAssessment).toHaveBeenCalledTimes(1)
    expect(onAssessed).toHaveBeenCalledTimes(1)
})
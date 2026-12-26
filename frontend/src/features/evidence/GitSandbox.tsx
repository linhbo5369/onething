import { useEffect, useState } from 'react'
import { ApiRequestError } from '../../shared/api/client'
import type { ProofOfLearning } from '../../shared/api/types'
import { ProofDetails } from './ProofRecordView'
import { submitGitAssessment } from './evidenceApi'
import {
    submitGitAction,
    type GitAction,
    type GitState,
} from './gitApi'

function isStaleChallengeError(error: unknown) {
    return error instanceof ApiRequestError &&
        error.status === 409 &&
        (error.code === 'STALE_GOAL_VERSION' ||
            error.code === 'CHALLENGE_MISMATCH' ||
            error.code === 'challenge_mismatch' ||
            error.code === 'assessment_mismatch')
}

const staleChallengeMessage =
    'Your learning goal or challenge has changed. Reopen the current challenge.'

interface GitSandboxProps {
    sessionId: string
    challengeId: string
    goalVersion: number
    onAssessed?: (proof: ProofOfLearning) => void
}

export function GitSandbox(props: GitSandboxProps) {
    return (
        <GitSandboxForm
            key={JSON.stringify([
                props.sessionId,
                props.challengeId,
                props.goalVersion,
            ])}
            {...props}
        />
    )
}

function GitSandboxForm({
    sessionId,
    challengeId,
    goalVersion,
    onAssessed,
}: GitSandboxProps) {
    const [state, setState] = useState<GitState | null>(null)
    const [branchName, setBranchName] = useState('')
    const [message, setMessage] = useState('')
    const [error, setError] = useState('')
    const [busy, setBusy] = useState(true)
    const [proof, setProof] = useState<ProofOfLearning | null>(null)
    const [stale, setStale] = useState(false)

    useEffect(() => {
        let active = true

        submitGitAction(sessionId, {
            challenge_id: challengeId,
            goal_version: goalVersion,
            action: 'status',
            arguments: {},
        })
            .then(response => {
                if (active) setState(response.state)
            })
            .catch((err: unknown) => {
                if (active) {
                    if (isStaleChallengeError(err)) {
                        setStale(true)
                        setError(staleChallengeMessage)
                    } else {
                        setError(
                            err instanceof Error ? err.message : String(err),
                        )
                    }
                }
            })
            .finally(() => {
                if (active) setBusy(false)
            })

        return () => {
            active = false
        }
    }, [sessionId, challengeId, goalVersion])

    async function execute(
        action: GitAction,
        args: Record<string, unknown> = {},
    ) {
        setBusy(true)
        setError('')

        try {
            const response = await submitGitAction(sessionId, {
                challenge_id: challengeId,
                goal_version: goalVersion,
                action,
                arguments: args,
            })

            setState(response.state)

            if (action !== 'status') {
                setProof(null)
            }
        } catch (err) {
            if (isStaleChallengeError(err)) {
                setStale(true)
                setError(staleChallengeMessage)
            } else {
                setError(
                    err instanceof Error ? err.message : String(err),
                )
            }
        } finally {
            setBusy(false)
        }
    }

    async function assess() {
        setBusy(true)
        setError('')
        setProof(null)

        try {
            const result = await submitGitAssessment({
                session_id: sessionId,
                challenge_id: challengeId,
                goal_version: goalVersion,
            })

            setProof(result)
            try {
                onAssessed?.(result)
            } catch {
                // The assessment succeeded; callback failures are consumer errors.
            }
        } catch (err) {
            if (isStaleChallengeError(err)) {
                setStale(true)
                setError(staleChallengeMessage)
            } else {
                setError(
                    err instanceof Error ? err.message : String(err),
                )
            }
        } finally {
            setBusy(false)
        }
    }

    return (
        <section aria-label="Git Sandbox" className="flex min-w-0 flex-col gap-4 rounded-gadget bg-surface-container p-4 sm:p-6">
            <h2 className="font-display text-xl font-bold text-on-surface"
            >
                Git Playground
            </h2>

            {error && (
                <p role="alert" className="rounded-tile bg-error-container p-3 text-sm text-error">
                    {error}
                </p>
            )}

            {busy && (
                <p role="status" className="text-sm text-on-surface-variant">
                    Processing...
                </p>
            )}

            {!state && !busy && (
                <button disabled={stale} onClick={() => void execute('status')}>
                    Retry
                </button>
            )}

            {state && (
                <fieldset disabled={busy || stale} className="grid min-w-0 gap-4">
                    <legend className="mb-3 font-display text-sm font-semibold text-on-surface-variant">
                        Repository actions
                    </legend>

                    <div className="grid min-w-0 gap-3 rounded-tile bg-surface-container-lowest p-4">
                        <p className="flex flex-wrap items-center justify-between gap-2 text-sm">
                            Current branch:
                            <span className="rounded-pill bg-pastel-aqua px-3 py-1 font-mono text-xs font-medium text-on-pastel-aqua">
                                {state.current_branch}
                            </span>
                        </p>
                        <input
                            className="min-h-11 w-full rounded-tile bg-surface-container-low px-4 text-sm text-on-surface placeholder:text-on-surface-variant disabled:opacity-50"
                            aria-label="New branch name"
                            value={branchName}
                            onChange={e => setBranchName(e.target.value)}
                            placeholder="Branch name"
                        />

                        <button
                            className="min-h-11 rounded-pill bg-primary px-4 py-2 text-sm font-semibold text-on-primary transition-colors hover:bg-on-surface-variant disabled:cursor-not-allowed disabled:opacity-50"
                            disabled={!branchName.trim()}
                            onClick={() => void execute('create_branch', {
                                branch_name: branchName.trim(),
                            })}
                        >
                            Create branch
                        </button>

                        <h3 className="font-display text-base font-semibold">
                            Branches
                        </h3>

                        {state.branches.map(branch => (
                            <button
                                className="min-h-9 rounded-pill bg-surface-container-low px-4 py-2 text-sm font-semibold text-on-surface hover:bg-pastel-butter disabled:cursor-not-allowed disabled:opacity-50"
                                key={branch}
                                disabled={branch === state.current_branch}
                                onClick={() => void execute('switch_branch', {
                                    branch_name: branch,
                                })}
                            >
                                Switch to {branch}
                            </button>
                        ))}

                    </div>

                    <div className="grid min-w-0 gap-3 rounded-tile bg-surface-container-lowest p-4">
                        <h3 className="font-display text-base font-semibold">
                            Working tree
                        </h3>

                        {Object.entries(state.working_tree)
                            .filter(([file]) =>
                                !state.staged_files.includes(file),
                            )
                            .map(([file, status]) => (
                                <div key={file} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-container-low p-3">
                                    <span className="break-all font-mono text-sm">
                                        {file} — {status}
                                    </span>

                                    <button
                                        className="rounded-pill bg-pastel-butter px-3 py-2 text-xs font-semibold text-on-pastel-butter hover:bg-pastel-aqua disabled:opacity-50"
                                        onClick={() =>
                                            void execute('stage', {
                                                files: [file],
                                            })
                                        }>
                                        Stage {file}
                                    </button>
                                </div>
                            ))}

                    </div>

                    <div className="grid min-w-0 gap-3 rounded-tile bg-surface-container-lowest p-4">
                        <h3 className="font-display text-base font-semibold">
                            Staging area
                        </h3>

                        {state.staged_files.map(file => (
                            <div key={file} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-container-low p-3">
                                <span className="break-all font-mono text-sm">
                                    {file}
                                </span>

                                <button
                                    className="rounded-pill bg-surface-container px-3 py-2 text-xs font-semibold text-on-surface hover:bg-pastel-aqua disabled:opacity-50"
                                    onClick={() =>
                                        void execute('unstage', {
                                            files: [file],
                                        })
                                    }>
                                    Unstage {file}
                                </button>
                            </div>
                        ))}

                        <input
                            className="min-h-11 w-full rounded-tile bg-surface-container-low px-4 text-sm text-on-surface placeholder:text-on-surface-variant disabled:opacity-50"
                            aria-label="Commit message"
                            value={message}
                            onChange={e => setMessage(e.target.value)}
                            placeholder="Commit message"
                        />

                        <button
                            className="min-h-11 rounded-pill bg-primary px-4 py-2 text-sm font-semibold text-on-primary hover:bg-on-surface-variant disabled:cursor-not-allowed disabled:opacity-50"
                            disabled={
                                !message.trim() ||
                                state.staged_files.length === 0
                            }
                            onClick={() => void execute('commit', {
                                message: message.trim(),
                            })}
                        >
                            Commit staged files
                        </button>

                    </div>

                    <div className="grid min-w-0 gap-3 rounded-tile bg-surface-container-lowest p-4">
                        <h3 className="font-display text-base font-semibold">
                            Commit history
                        </h3>

                        {state.commits.map((commit, index) => (
                            <div key={index} className="rounded-lg bg-surface-container-low p-3">
                                <p className="break-words text-sm font-semibold">
                                    {commit.message} ({commit.branch})
                                </p>
                                <p className="break-all font-mono text-xs text-on-surface-variant">
                                    {commit.files.join(', ')}
                                </p>
                            </div>
                        ))}

                    </div>

                    <div className="min-w-0 rounded-tile bg-primary p-4 text-on-primary">
                        <h3 className="mb-3 font-mono text-xs font-medium text-pastel-aqua">
                            Repository status
                        </h3>

                        <div className="grid gap-3 break-words font-mono text-xs leading-relaxed">
                            <p>On branch {state.current_branch}</p>

                            <div>
                                <p className="text-pastel-aqua">
                                    Changes not staged:
                                </p>

                                {Object.entries(state.working_tree)
                                    .filter(([file]) => !state.staged_files.includes(file))
                                    .map(([file, status]) => (
                                        <p key={file} className="pl-3">
                                            {status}: {file}
                                        </p>
                                    ))}
                            </div>

                            <div>
                                <p className="text-pastel-aqua">
                                    Staged files: {state.staged_files.length}
                                </p>

                                {state.staged_files.map(file => (
                                    <p key={file} className="pl-3">
                                        {file}
                                    </p>
                                ))}
                            </div>

                            <p>Commits: {state.commits.length}</p>
                        </div>
                    </div>

                    <button
                        className="justify-self-end rounded-pill px-3 py-2 text-sm font-medium text-on-surface-variant hover:bg-surface-container-low disabled:opacity-50"
                        onClick={() => void execute('reset')}
                    >
                        Reset sandbox
                    </button>

                    <div className="grid gap-3 sm:grid-cols-2">
                        <button
                            type="button"
                            className="min-h-12 rounded-pill bg-pastel-aqua px-4 py-3 text-sm font-semibold text-on-pastel-aqua transition-colors hover:bg-tertiary-container disabled:cursor-not-allowed disabled:opacity-50"
                            onClick={() => void execute('status')}
                        >
                            Run Git Check
                        </button>

                        <button
                            type="button"
                            className="min-h-12 rounded-pill bg-primary px-4 py-3 text-sm font-semibold text-on-primary transition-colors hover:bg-on-surface-variant disabled:cursor-not-allowed disabled:opacity-50"
                            onClick={() => void assess()}
                        >
                            Finish &amp; View Proof
                        </button>
                    </div>
                </fieldset>
            )}

            {proof && <ProofDetails proof={proof} />}
        </section>
    )
}

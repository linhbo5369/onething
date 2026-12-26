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
            setProof(null)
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
        <section aria-label="Git Sandbox">
            <h2>Git Sandbox</h2>

            {error && <p role="alert">{error}</p>}
            {busy && <p role="status">Processing...</p>}

            {!state && !busy && (
                <button disabled={stale} onClick={() => void execute('status')}>
                    Retry
                </button>
            )}

            {state && (
                <fieldset disabled={busy || stale}>
                    <legend>Repository actions</legend>

                    <p>Current branch: {state.current_branch}</p>

                    <input
                        aria-label="New branch name"
                        value={branchName}
                        onChange={e => setBranchName(e.target.value)}
                        placeholder="Branch name"
                    />

                    <button
                        disabled={!branchName.trim()}
                        onClick={() => void execute('create_branch', {
                            branch_name: branchName.trim(),
                        })}
                    >
                        Create branch
                    </button>

                    <h3>Branches</h3>

                    {state.branches.map(branch => (
                        <button
                            key={branch}
                            disabled={branch === state.current_branch}
                            onClick={() => void execute('switch_branch', {
                                branch_name: branch,
                            })}
                        >
                            Switch to {branch}
                        </button>
                    ))}

                    <h3>Working tree</h3>

                    {Object.entries(state.working_tree)
                        .filter(([file]) =>
                            !state.staged_files.includes(file),
                        )
                        .map(([file, status]) => (
                            <div key={file}>
                                <span>{file} — {status}</span>

                                <button onClick={() =>
                                    void execute('stage', {
                                        files: [file],
                                    })
                                }>
                                    Stage {file}
                                </button>
                            </div>
                        ))}

                    <h3>Staging area</h3>

                    {state.staged_files.map(file => (
                        <div key={file}>
                            <span>{file}</span>

                            <button onClick={() =>
                                void execute('unstage', {
                                    files: [file],
                                })
                            }>
                                Unstage {file}
                            </button>
                        </div>
                    ))}

                    <input
                        aria-label="Commit message"
                        value={message}
                        onChange={e => setMessage(e.target.value)}
                        placeholder="Commit message"
                    />

                    <button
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

                    <h3>Commit history</h3>

                    {state.commits.map((commit, index) => (
                        <div key={index}>
                            <p>{commit.message} ({commit.branch})</p>
                            <p>{commit.files.join(', ')}</p>
                        </div>
                    ))}

                    <button onClick={() => void execute('reset')}>
                        Reset sandbox
                    </button>

                    <button onClick={() => void assess()}>
                        Submit assessment
                    </button>
                </fieldset>
            )}

            {proof && <ProofDetails proof={proof} />}
        </section>
    )
}

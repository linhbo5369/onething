import { useEffect, useState } from 'react'
import {
    submitGitAction,
    type GitAction,
    type GitState,
} from './gitApi'
import { submitGitAssessment } from './evidenceApi'
import type { ProofOfLearning } from '../../shared/api/types'

interface GitSandboxProps {
    sessionId: string
    challengeId: string
    goalVersion: number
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
}: GitSandboxProps) {
    const [state, setState] = useState<GitState | null>(null)
    const [branchName, setBranchName] = useState('')
    const [message, setMessage] = useState('')
    const [error, setError] = useState('')
    const [busy, setBusy] = useState(true)
    const [proof, setProof] = useState<ProofOfLearning | null>(null)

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
                    setError(
                        err instanceof Error ? err.message : String(err),
                    )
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
            setError(
                err instanceof Error ? err.message : String(err),
            )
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
        } catch (err) {
            setError(
                err instanceof Error ? err.message : String(err),
            )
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
                <button onClick={() => void execute('status')}>
                    Retry
                </button>
            )}

            {state && (
                <fieldset disabled={busy}>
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

            {proof && (
                <section aria-label="Assessment result">
                    <h3>Proof of Learning</h3>
                    <p>Result: {proof.status}</p>

                    {proof.evidence.map(item => (
                        <div key={item.evidence_id}>
                            <p>{item.criterion_id}</p>
                            <p>{item.passed ? 'Passed' : 'Not passed'}</p>
                            <p>{item.feedback}</p>
                        </div>
                    ))}
                </section>
            )}
        </section>
    )
}
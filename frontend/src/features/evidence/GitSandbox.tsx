import { useEffect, useState } from 'react'
import { ApiRequestError } from '../../shared/api/client'
import type { ProofOfLearning } from '../../shared/api/types'
import { Button } from '../../shared/ui/Button'
import { Card } from '../../shared/ui/Card'
import { Badge } from '../../shared/ui/Badge'
import { Input } from '../../shared/ui/Input'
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
        <section
            aria-label="Git Sandbox"
            className="flex min-w-0 flex-col gap-4 rounded-gadget bg-surface-container p-4 sm:p-6"
        >
            <h2 className="font-display text-xl font-bold text-on-surface">
                Git Playground
            </h2>

            {error && (
                <p
                    role="alert"
                    className="rounded-tile bg-error-container p-3 text-sm text-on-error-container"
                >
                    {error}
                </p>
            )}

            {busy && (
                <p
                    role="status"
                    className="text-sm text-on-surface-variant"
                >
                    Processing...
                </p>
            )}

            {!state && !busy && (
                <Button
                    variant="secondary"
                    disabled={stale}
                    onClick={() => void execute('status')}
                >
                    Retry
                </Button>
            )}

            {state && (
                <fieldset
                    disabled={busy || stale}
                    className="grid min-w-0 gap-4"
                >
                    <legend className="mb-3 font-display text-sm font-semibold text-on-surface-variant">
                        Repository actions
                    </legend>

                    <Card className="grid min-w-0 gap-3">
                        <p className="flex flex-wrap items-center justify-between gap-2 text-sm">
                            Current branch:
                            <Badge tone="info" className="font-mono break-all">
                                {state.current_branch}
                            </Badge>
                        </p>

                        <Input
                            aria-label="New branch name"
                            value={branchName}
                            onChange={e => setBranchName(e.target.value)}
                            placeholder="Branch name"
                        />

                        <Button
                            variant="primary"
                            fullWidth
                            disabled={!branchName.trim()}
                            onClick={() => void execute('create_branch', {
                                branch_name: branchName.trim(),
                            })}
                        >
                            Create branch
                        </Button>

                        <h3 className="font-display text-base font-semibold">
                            Branches
                        </h3>

                        {state.branches.map(branch => (
                            <Button
                                variant="secondary"
                                size="sm"
                                key={branch}
                                disabled={branch === state.current_branch}
                                onClick={() => void execute('switch_branch', {
                                    branch_name: branch,
                                })}
                            >
                                Switch to {branch}
                            </Button>
                        ))}
                    </Card>

                    <Card className="grid min-w-0 gap-3">
                        <h3 className="font-display text-base font-semibold">
                            Working tree
                        </h3>

                        {Object.entries(state.working_tree)
                            .filter(([file]) =>
                                !state.staged_files.includes(file),
                            )
                            .map(([file, status]) => (
                                <div
                                    key={file}
                                    className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-container-low p-3"
                                >
                                    <span className="break-all font-mono text-sm">
                                        {file} — {status}
                                    </span>

                                    <Button
                                        variant="pastel"
                                        size="sm"
                                        onClick={() =>
                                            void execute('stage', {
                                                files: [file],
                                            })
                                        }
                                    >
                                        Stage {file}
                                    </Button>
                                </div>
                            ))}
                    </Card>

                    <Card className="grid min-w-0 gap-3">
                        <h3 className="font-display text-base font-semibold">
                            Staging area
                        </h3>

                        {state.staged_files.map(file => (
                            <div
                                key={file}
                                className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-container-low p-3"
                            >
                                <span className="break-all font-mono text-sm">
                                    {file}
                                </span>

                                <Button
                                    variant="secondary"
                                    size="sm"
                                    onClick={() =>
                                        void execute('unstage', {
                                            files: [file],
                                        })
                                    }
                                >
                                    Unstage {file}
                                </Button>
                            </div>
                        ))}

                        <Input
                            aria-label="Commit message"
                            value={message}
                            onChange={e => setMessage(e.target.value)}
                            placeholder="Commit message"
                        />

                        <Button
                            variant="primary"
                            fullWidth
                            disabled={
                                !message.trim() ||
                                state.staged_files.length === 0
                            }
                            onClick={() => void execute('commit', {
                                message: message.trim(),
                            })}
                        >
                            Commit staged files
                        </Button>
                    </Card>

                    <Card className="grid min-w-0 gap-3">
                        <h3 className="font-display text-base font-semibold">
                            Commit history
                        </h3>

                        {state.commits.map((commit, index) => (
                            <div
                                key={index}
                                className="rounded-lg bg-surface-container-low p-3"
                            >
                                <p className="break-words text-sm font-semibold">
                                    {commit.message} ({commit.branch})
                                </p>

                                <p className="break-all font-mono text-xs text-on-surface-variant">
                                    {commit.files.join(', ')}
                                </p>
                            </div>
                        ))}
                    </Card>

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
                                    .filter(([file]) =>
                                        !state.staged_files.includes(file),
                                    )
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

                    <Button
                        variant="ghost"
                        size="sm"
                        className="justify-self-end"
                        onClick={() => void execute('reset')}
                    >
                        Reset sandbox
                    </Button>

                    <div className="grid gap-3 sm:grid-cols-2">
                        <Button
                            type="button"
                            variant="pastel"
                            size="lg"
                            fullWidth
                            onClick={() => void execute('status')}
                        >
                            Run Git Check
                        </Button>

                        <Button
                            type="button"
                            variant="primary"
                            size="lg"
                            fullWidth
                            onClick={() => void assess()}
                        >
                            Finish &amp; View Proof
                        </Button>
                    </div>
                </fieldset>
            )}

            {proof && <ProofDetails proof={proof} />}
        </section>
    )
}
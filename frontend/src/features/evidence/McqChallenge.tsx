import { useState } from 'react'
import { ApiRequestError } from '../../shared/api/client'
import type { ProofOfLearning } from '../../shared/api/types'
import { Badge } from '../../shared/ui/Badge'
import { Button } from '../../shared/ui/Button'
import { Card } from '../../shared/ui/Card'
import { buildProofRows } from './buildProofRows'
import { submitMcq } from './evidenceApi'
import { McqQuestion } from './McqQuestion'
import { ProofDetails } from './ProofRecordView'

type McqChallengeProps = {
    sessionId: string
    challengeId: string
    goalVersion: number
    question: string
    options: readonly { option_id: string; text: string }[]
    criteria: Parameters<typeof buildProofRows>[0]
    onAssessed?: (proof: ProofOfLearning) => void
}

function McqForm(props: McqChallengeProps) {
    const [selectedId, setSelectedId] = useState('')
    const [submitting, setSubmitting] = useState(false)
    const [error, setError] = useState('')
    const [proof, setProof] = useState<ProofOfLearning | null>(null)
    const [stale, setStale] = useState(false)

    async function handleSubmit() {
        if (!selectedId || submitting || stale) return

        setSubmitting(true)
        setError('')

        try {
            const result = await submitMcq({
                session_id: props.sessionId,
                challenge_id: props.challengeId,
                goal_version: props.goalVersion,
                selected_option_id: selectedId,
            })
            setProof(result)
            try {
                props.onAssessed?.(result)
            } catch {
                // The assessment succeeded; callback failures are consumer errors.
            }
        } catch (cause) {
            if (
                cause instanceof ApiRequestError &&
                cause.status === 409 &&
                (cause.code === 'STALE_GOAL_VERSION' ||
                    cause.code === 'CHALLENGE_MISMATCH' ||
                    cause.code === 'challenge_mismatch' ||
                    cause.code === 'assessment_mismatch')
            ) {
                setStale(true)
                setError('Your learning goal or challenge has changed. Reopen the current challenge.')
            } else {
                setError(
                    cause instanceof ApiRequestError
                        ? cause.message
                        : 'Unable to submit your answer. Please try again.',
                )
            }
        } finally {
            setSubmitting(false)
        }
    }

    function handleRetry() {
        setProof(null)
        setSelectedId('')
        setError('')
    }

    if (proof) {
        return (
            <div className="flex min-w-0 flex-col gap-4">
                <ProofDetails
                    proof={proof}
                    contract={{
                        session_id: props.sessionId,
                        challenge_id: props.challengeId,
                        goal_version: props.goalVersion,
                        success_criteria: props.criteria,
                    }}
                />

                {(proof.status === 'partial' ||
                    proof.status === 'not_yet') && (
                        <Card className="grid min-w-0 gap-3">
                            <h3 className="font-display text-base font-semibold">
                                Keep learning
                            </h3>

                            <p className="text-sm leading-relaxed text-on-surface-variant">
                                Review the feedback above and try answering again.
                            </p>

                            <Button
                                type="button"
                                variant="primary"
                                size="lg"
                                fullWidth
                                disabled={submitting || stale}
                                onClick={handleRetry}
                            >
                                Try again
                            </Button>
                        </Card>
                    )}
            </div>
        )
    }

    return (
        <form
            className="flex min-w-0 flex-col gap-4 rounded-gadget bg-surface-container p-4 sm:p-6"
            onSubmit={event => {
                event.preventDefault()
                void handleSubmit()
            }}
        >
            <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="font-display text-xl font-bold text-on-surface">
                    Knowledge Check
                </h2>

                <Badge tone="info">
                    MCQ
                </Badge>
            </div>

            <Card className="min-w-0">
                <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-on-surface-variant">
                    Select one answer
                </p>

                <fieldset
                    disabled={submitting || stale}
                    className="grid min-w-0 gap-3"
                >
                    <legend className="mb-4 w-full min-w-0 break-words font-display text-lg font-semibold leading-relaxed text-on-surface">
                        <McqQuestion question={props.question} />
                    </legend>

                    {props.options.map((option, index) => (
                        <label
                            key={option.option_id}
                            className={`relative flex min-w-0 items-center gap-3 rounded-tile p-3 transition-colors sm:p-4 ${submitting || stale
                                ? 'cursor-not-allowed opacity-60'
                                : 'cursor-pointer'
                                } ${selectedId === option.option_id
                                    ? 'bg-secondary-container text-on-secondary-container'
                                    : 'bg-surface-container-low text-on-surface hover:bg-pastel-butter'
                                }`}
                        >
                            <span
                                aria-hidden="true"
                                className={`flex size-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${selectedId === option.option_id
                                    ? 'bg-secondary text-on-secondary'
                                    : 'bg-surface-container-lowest text-on-surface-variant'
                                    }`}
                            >
                                {String.fromCharCode(65 + index)}
                            </span>

                            <span className="min-w-0 flex-1 break-words text-sm font-medium leading-relaxed">
                                {option.text}
                            </span>

                            <input
                                type="radio"
                                name="mcq-answer"
                                value={option.option_id}
                                checked={selectedId === option.option_id}
                                onChange={() => setSelectedId(option.option_id)}
                                className="size-5 shrink-0 accent-secondary"
                            />
                        </label>
                    ))}
                </fieldset>
            </Card>

            {error && (
                <p
                    role="alert"
                    className="break-words rounded-tile bg-error-container p-3 text-sm text-on-error-container"
                >
                    {error}
                </p>
            )}

            <Button
                type="submit"
                variant="primary"
                size="lg"
                fullWidth
                disabled={!selectedId || submitting || stale}
            >
                {submitting ? 'Submitting…' : 'Finish & View Proof'}
            </Button>
        </form>
    )
}

export function McqChallenge(props: McqChallengeProps) {
    const key = JSON.stringify([props.sessionId, props.challengeId, props.goalVersion])
    return <McqForm key={key} {...props} />
}

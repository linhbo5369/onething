import { useState } from 'react'
import { ApiRequestError } from '../../shared/api/client'
import type { ProofOfLearning } from '../../shared/api/types'
import { buildProofRows } from './buildProofRows'
import { submitMcq } from './evidenceApi'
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

    if (proof) {
        return (
            <ProofDetails
                proof={proof}
                contract={{
                    session_id: props.sessionId,
                    challenge_id: props.challengeId,
                    goal_version: props.goalVersion,
                    success_criteria: props.criteria,
                }}
            />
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

                <span className="rounded-pill bg-pastel-aqua px-3 py-1 text-xs font-semibold text-on-pastel-aqua">
                    MCQ
                </span>
            </div>

            <div className="min-w-0 rounded-tile bg-surface-container-lowest p-4 sm:p-5">
                <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-on-surface-variant">
                    Select one answer
                </p>

                <fieldset
                    disabled={submitting || stale}
                    className="grid min-w-0 gap-3"
                >
                    <legend className="mb-4 break-words font-display text-lg font-semibold leading-relaxed text-on-surface">
                        {props.question}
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
            </div>

            {error && (
                <p
                    role="alert"
                    className="break-words rounded-tile bg-error-container p-3 text-sm text-error"
                >
                    {error}
                </p>
            )}

            <button
                type="submit"
                disabled={!selectedId || submitting || stale}
                className="min-h-12 w-full rounded-pill bg-primary px-4 py-3 text-sm font-semibold text-on-primary transition-colors hover:bg-on-surface-variant disabled:cursor-not-allowed disabled:opacity-50"
            >
                {submitting ? 'Submitting…' : 'Finish & View Proof'}
            </button>
        </form>
    )
}

export function McqChallenge(props: McqChallengeProps) {
    const key = JSON.stringify([props.sessionId, props.challengeId, props.goalVersion])
    return <McqForm key={key} {...props} />
}

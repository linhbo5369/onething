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
            onSubmit={event => {
                event.preventDefault()
                void handleSubmit()
            }}
        >
            <fieldset disabled={submitting || stale}>
                <legend>{props.question}</legend>
                {props.options.map(option => (
                    <label key={option.option_id} style={{ display: 'block' }}>
                        <input
                            type="radio"
                            name="mcq-answer"
                            value={option.option_id}
                            checked={selectedId === option.option_id}
                            onChange={() => setSelectedId(option.option_id)}
                        />
                        {' '}{option.text}
                    </label>
                ))}
            </fieldset>

            <button type="submit" disabled={!selectedId || submitting || stale}>
                {submitting ? 'Submitting…' : 'Submit answer'}
            </button>

            {error && <p role="alert">{error}</p>}
        </form>
    )
}

export function McqChallenge(props: McqChallengeProps) {
    const key = JSON.stringify([props.sessionId, props.challengeId, props.goalVersion])
    return <McqForm key={key} {...props} />
}

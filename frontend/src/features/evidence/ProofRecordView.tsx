import { useEffect, useState } from 'react'
import { ApiRequestError } from '../../shared/api/client'
import type { ProofOfLearning } from '../../shared/api/types'
import { buildProofRows } from './buildProofRows'
import { getProofRecord } from './evidenceApi'

type ContractSnapshot = {
    session_id: string
    challenge_id: string
    goal_version: number
    success_criteria: Parameters<typeof buildProofRows>[0]
}

type ProofDetailsProps = {
    proof: ProofOfLearning
    contract?: ContractSnapshot
}

const statusLabels = {
    passed: 'Passed',
    partial: 'Partially achieved',
    not_yet: 'Not yet achieved',
}

export function ProofDetails({ proof, contract }: ProofDetailsProps) {
    const matchingContract =
        contract?.session_id === proof.session_id &&
        contract.challenge_id === proof.challenge_id &&
        contract.goal_version === proof.goal_version

    const rows =
        contract && matchingContract
            ? buildProofRows(contract.success_criteria, proof.evidence)
            : proof.evidence.map(item => ({
                criterion_id: item.criterion_id,
                description: item.criterion_id,
                evidence: item,
            }))

    return (
        <section aria-label="Proof of learning">
            <h1>Proof of learning</h1>
            <h2>{proof.agreed_goal}</h2>
            <p>Outcome: {statusLabels[proof.status]}</p>

            <ul>
                {rows.map(row => (
                    <li key={row.criterion_id}>
                        <strong>{row.description}</strong>
                        {row.evidence ? (
                            <>
                                <p>{row.evidence.passed ? 'Achieved' : 'Not yet achieved'}</p>
                                <p>{row.evidence.feedback}</p>
                                {row.evidence.assisted && <p>Completed with a hint</p>}
                            </>
                        ) : (
                            <p>No evidence recorded</p>
                        )}
                    </li>
                ))}
            </ul>
        </section>
    )
}

type LoadState =
    | { status: 'loading' }
    | { status: 'ready'; proof: ProofOfLearning }
    | { status: 'error'; message: string }

type RecordViewProps = {
    recordId: string
    contract?: ContractSnapshot
}

function RecordLoader({ recordId, contract }: RecordViewProps) {
    const [state, setState] = useState<LoadState>({ status: 'loading' })

    useEffect(() => {
        const controller = new AbortController()

        getProofRecord(recordId, controller.signal)
            .then(proof => {
                if (!controller.signal.aborted) {
                    setState({ status: 'ready', proof })
                }
            })
            .catch((error: unknown) => {
                if (controller.signal.aborted) return

                const message =
                    error instanceof ApiRequestError && error.status === 404
                        ? 'This proof record could not be found.'
                        : 'Unable to load this proof record.'

                setState({ status: 'error', message })
            })

        return () => controller.abort()
    }, [recordId])

    if (state.status === 'loading') return <p role="status">Loading proof…</p>
    if (state.status === 'error') return <p role="alert">{state.message}</p>

    return <ProofDetails proof={state.proof} contract={contract} />
}

export function ProofRecordView(props: RecordViewProps) {
    return <RecordLoader key={props.recordId} {...props} />
}
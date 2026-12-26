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

const statusStyles = {
    passed: 'bg-pastel-butter text-success',
    partial: 'bg-surface-container-lowest text-warning',
    not_yet: 'bg-error-container text-error',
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

    const achievedCount = rows.filter(
        row => row.evidence?.passed === true,
    ).length

    const assistedCount = proof.evidence.filter(
        item => item.assisted,
    ).length

    return (
        <section
            aria-label="Proof of learning"
            className="flex min-w-0 flex-col gap-4"
        >
            <div className="grid min-w-0 gap-5 rounded-gadget bg-secondary-container p-5 sm:p-6">
                <div className="grid min-w-0 gap-3">
                    <h1 className="text-xs font-semibold uppercase tracking-widest text-on-secondary-container">
                        Proof of learning
                    </h1>

                    <h2 className="break-words font-display text-2xl font-bold leading-tight text-on-surface sm:text-3xl">
                        {proof.agreed_goal}
                    </h2>

                    <p
                        className={`w-fit max-w-full rounded-pill px-4 py-2 text-sm font-semibold ${statusStyles[proof.status]}`}
                    >
                        Outcome: {statusLabels[proof.status]}
                    </p>
                </div>

                <dl className="grid grid-cols-1 gap-3 min-[400px]:grid-cols-3">
                    <div className="min-w-0 rounded-tile bg-surface-container-lowest p-3 sm:p-4">
                        <dt className="text-xs font-medium text-on-surface-variant">
                            {matchingContract
                                ? 'Criteria achieved'
                                : 'Recorded criteria achieved'}
                        </dt>

                        <dd className="mt-2 font-display text-2xl font-bold text-on-surface">
                            {achievedCount}/{rows.length}
                        </dd>
                    </div>

                    <div className="min-w-0 rounded-tile bg-surface-container-lowest p-3 sm:p-4">
                        <dt className="text-xs font-medium text-on-surface-variant">
                            Evidence records
                        </dt>

                        <dd className="mt-2 font-display text-2xl font-bold text-on-surface">
                            {proof.evidence.length}
                        </dd>
                    </div>

                    <div className="min-w-0 rounded-tile bg-surface-container-lowest p-3 sm:p-4">
                        <dt className="text-xs font-medium text-on-surface-variant">
                            Goal version
                        </dt>

                        <dd className="mt-2 font-mono text-2xl font-medium text-on-surface">
                            {proof.goal_version}
                        </dd>
                    </div>
                </dl>
            </div>

            <div className="grid min-w-0 gap-4 rounded-gadget bg-surface-container-lowest p-4 sm:p-6">
                <div className="flex flex-wrap items-center justify-between gap-3">
                    <h3 className="font-display text-lg font-bold text-on-surface">
                        Verified evidence
                    </h3>

                    <span className="rounded-pill bg-surface-container-low px-3 py-1 text-xs font-medium text-on-surface-variant">
                        Assisted evidence: {assistedCount}
                    </span>
                </div>

                {rows.length === 0 && (
                    <p className="rounded-tile bg-surface-container-low p-4 text-sm text-on-surface-variant">
                        No evidence recorded
                    </p>
                )}

                <ul className="grid min-w-0 gap-3">
                    {rows.map(row => (
                        <li
                            key={row.criterion_id}
                            className="grid min-w-0 gap-3 rounded-tile bg-surface-container-low p-4"
                        >
                            <div className="flex min-w-0 flex-wrap items-start justify-between gap-3">
                                <strong className="min-w-0 break-words text-sm font-semibold text-on-surface">
                                    {row.description}
                                </strong>

                                {row.evidence && (
                                    <p
                                        className={`rounded-pill px-3 py-1 text-xs font-semibold ${row.evidence.passed
                                            ? 'bg-pastel-butter text-success'
                                            : 'bg-error-container text-error'
                                            }`}
                                    >
                                        {row.evidence.passed
                                            ? 'Achieved'
                                            : 'Not yet achieved'}
                                    </p>
                                )}
                            </div>

                            {row.evidence ? (
                                <>
                                    <p className="break-words text-sm leading-relaxed text-on-surface-variant">
                                        {row.evidence.feedback}
                                    </p>

                                    <p className="text-xs font-medium text-on-surface-variant">
                                        {row.evidence.assisted
                                            ? 'Completed with a hint'
                                            : 'No assistance recorded'}
                                    </p>
                                </>
                            ) : (
                                <p className="text-sm text-on-surface-variant">
                                    No evidence recorded
                                </p>
                            )}
                        </li>
                    ))}
                </ul>
            </div>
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

    if (state.status === 'loading') {
        return (
            <div className="mx-auto w-full max-w-[1200px] px-4 py-6 sm:px-8">
                <div className="grid gap-4 rounded-gadget bg-surface-container-lowest p-6">
                    <p
                        role="status"
                        className="text-sm font-medium text-on-surface-variant"
                    >
                        Loading proof…
                    </p>

                    <div
                        aria-hidden="true"
                        className="grid animate-pulse gap-3 motion-reduce:animate-none"
                    >
                        <div className="h-6 w-2/3 rounded-pill bg-surface-container" />
                        <div className="h-4 w-1/2 rounded-pill bg-surface-container" />
                        <div className="h-24 rounded-tile bg-surface-container-low" />
                    </div>
                </div>
            </div>
        )
    }

    if (state.status === 'error') {
        return (
            <div className="mx-auto w-full max-w-[1200px] px-4 py-6 sm:px-8">
                <p
                    role="alert"
                    className="rounded-gadget bg-error-container p-5 text-sm font-medium text-error"
                >
                    {state.message}
                </p>
            </div>
        )
    }

    return (
        <div className="mx-auto w-full max-w-[1200px] px-4 py-6 sm:px-8">
            <ProofDetails proof={state.proof} contract={contract} />
        </div>
    )
}

export function ProofRecordView(props: RecordViewProps) {
    return <RecordLoader key={props.recordId} {...props} />
}
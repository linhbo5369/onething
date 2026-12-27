import { useEffect, useState } from 'react'
import { ApiRequestError } from '../../shared/api/client'
import type { ProofOfLearning } from '../../shared/api/types'
import { Badge } from '../../shared/ui/Badge'
import { Card } from '../../shared/ui/Card'
import { buildProofRows } from './buildProofRows'
import { getProofRecord } from './evidenceApi'
import { getLearningSession } from '../learning/learningApi'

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

const statusTones = {
    passed: 'success',
    partial: 'warning',
    not_yet: 'error',
} as const

export function ProofDetails({ proof, contract }: ProofDetailsProps) {
    const matchingContract =
        contract?.session_id === proof.session_id &&
        contract.challenge_id === proof.challenge_id &&
        contract.goal_version === proof.goal_version

    const rows =
        contract && matchingContract
            ? buildProofRows(contract.success_criteria, proof.evidence)
            : proof.evidence.map((item, index) => ({
                criterion_id: item.criterion_id,
                description: `Criterion ${index + 1}`,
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

                    <Badge
                        tone={statusTones[proof.status]}
                        size="md"
                        className="max-w-full"
                    >
                        Outcome: {statusLabels[proof.status]}
                    </Badge>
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

            <Card className="grid min-w-0 gap-4">                <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 className="font-display text-lg font-bold text-on-surface">
                    Verified evidence
                </h3>

                <Badge tone="neutral">
                    Assisted evidence: {assistedCount}
                </Badge>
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
                                    <Badge
                                        tone={row.evidence.passed ? 'success' : 'error'}
                                    >
                                        {row.evidence.passed
                                            ? 'Achieved'
                                            : 'Not yet achieved'}
                                    </Badge>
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
            </Card>
        </section>
    )
}

type LoadState =
    | { status: 'loading' }
    | {
        status: 'ready'
        proof: ProofOfLearning
        resolvedContract?: ContractSnapshot
    }
    | { status: 'error'; message: string }

type RecordViewProps = {
    recordId: string
    contract?: ContractSnapshot
}

function RecordLoader({ recordId, contract }: RecordViewProps) {
    const [state, setState] = useState<LoadState>({ status: 'loading' })

    useEffect(() => {
        const controller = new AbortController()

        async function loadRecord() {
            try {
                const proof = await getProofRecord(
                    recordId,
                    controller.signal,
                )

                if (controller.signal.aborted) return

                setState({
                    status: 'ready',
                    proof,
                })

                if (contract) return

                try {
                    const session = await getLearningSession(
                        proof.session_id,
                        controller.signal,
                    )

                    if (controller.signal.aborted) return

                    const matchesProof =
                        session.session_id === proof.session_id &&
                        session.challenge.challenge_id === proof.challenge_id &&
                        session.contract.goal_version === proof.goal_version

                    if (!matchesProof) return

                    setState({
                        status: 'ready',
                        proof,
                        resolvedContract: {
                            session_id: session.session_id,
                            challenge_id: session.challenge.challenge_id,
                            goal_version: session.contract.goal_version,
                            success_criteria: session.challenge.success_criteria,
                        },
                    })
                } catch {
                    // Keep the saved proof if session details are unavailable.
                }
            } catch (error: unknown) {
                if (controller.signal.aborted) return

                const message =
                    error instanceof ApiRequestError && error.status === 404
                        ? 'This proof record could not be found.'
                        : 'Unable to load this proof record.'

                setState({ status: 'error', message })
            }
        }

        void loadRecord()

        return () => controller.abort()
    }, [recordId, contract])

    if (state.status === 'loading') {
        return (
            <div className="mx-auto w-full max-w-[1200px] px-4 py-6 sm:px-8">
                <Card className="grid gap-4">                    <p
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
                </Card>
            </div >
        )
    }

    if (state.status === 'error') {
        return (
            <div className="mx-auto w-full max-w-[1200px] px-4 py-6 sm:px-8">
                <p
                    role="alert"
                    className="rounded-gadget bg-error-container p-5 text-sm font-medium text-on-error-container"                >
                    {state.message}
                </p>
            </div>
        )
    }

    return (
        <div className="mx-auto w-full max-w-[1200px] px-4 py-6 sm:px-8">
            <ProofDetails
                proof={state.proof}
                contract={contract ?? state.resolvedContract}
            />        </div>
    )
}

export function ProofRecordView(props: RecordViewProps) {
    return <RecordLoader key={props.recordId} {...props} />
}
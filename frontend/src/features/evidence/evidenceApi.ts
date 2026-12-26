import { api } from '../../shared/api/client'
import type { ProofOfLearning } from '../../shared/api/types'

type McqSubmission = {
    session_id: string
    challenge_id: string
    goal_version: number
    selected_option_id: string
}

export function submitMcq(submission: McqSubmission) {
    return api.post<ProofOfLearning>('/assessment', submission)
}

export function getProofRecord(recordId: string, signal?: AbortSignal) {
    return api.get<ProofOfLearning>(
        `/record/${encodeURIComponent(recordId)}`,
        signal,
    )
}

export function submitGitAssessment(request: {
    session_id: string
    challenge_id: string
    goal_version: number
}) {
    return api.post<ProofOfLearning>('/assessment', request)
}
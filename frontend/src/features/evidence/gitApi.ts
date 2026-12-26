import { api } from '../../shared/api/client'

export type GitAction =
    | 'status'
    | 'create_branch'
    | 'switch_branch'
    | 'stage'
    | 'unstage'
    | 'commit'
    | 'reset'

export interface GitCommit {
    branch: string
    message: string
    files: string[]
}

export interface GitState {
    current_branch: string
    branches: string[]
    working_tree: Record<string, string>
    staged_files: string[]
    commits: GitCommit[]
}

export interface GitActionResponse {
    session_id: string
    challenge_id: string
    goal_version: number
    accepted: boolean
    message: string
    state: GitState
}

export interface GitActionRequest {
    challenge_id: string
    goal_version: number
    action: GitAction
    arguments: Record<string, unknown>
}

export function submitGitAction(
    sessionId: string,
    request: GitActionRequest,
) {
    return api.post<GitActionResponse>(
        `/session/${encodeURIComponent(sessionId)}/git/action`,
        request,
    )
}
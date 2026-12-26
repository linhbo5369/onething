import { api } from '../../shared/api/client'
import type {
  CompleteNodeRequest,
  ExtendRequest,
  LearningSession,
  LessonContent,
  ReplanRequest,
  ReplanResponse,
} from '../../shared/api/types'

export function getLearningSession(sessionId: string, signal?: AbortSignal) {
  return api.get<LearningSession>(
    `/session/${encodeURIComponent(sessionId)}`,
    signal,
  )
}

export function completeLearningNode(
  sessionId: string,
  nodeId: string,
  request: CompleteNodeRequest,
  signal?: AbortSignal,
) {
  return api.post<LearningSession>(
    `/session/${encodeURIComponent(sessionId)}/nodes/${encodeURIComponent(nodeId)}/complete`,
    request,
    signal,
  )
}

export function replanLearningSession(
  sessionId: string,
  request: ReplanRequest,
  signal?: AbortSignal,
) {
  return api.post<ReplanResponse>(
    `/session/${encodeURIComponent(sessionId)}/replan`,
    request,
    signal,
  )
}

export function extendLearningSession(
  sessionId: string,
  request: ExtendRequest,
  signal?: AbortSignal,
) {
  return api.post<LearningSession>(
    `/session/${encodeURIComponent(sessionId)}/extend`,
    request,
    signal,
  )
}

export function getLearningLesson(
  sessionId: string,
  nodeId: string,
  signal?: AbortSignal,
) {
  return api.get<LessonContent>(
    `/session/${encodeURIComponent(sessionId)}/nodes/${encodeURIComponent(nodeId)}/lesson`,
    signal,
  )
}

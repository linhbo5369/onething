import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiRequestError } from '../../shared/api/client'
import type {
  CompleteNodeRequest,
  ExtendRequest,
  LearningSession,
  ReplanRequest,
  ReplanResponse,
} from '../../shared/api/types'
import {
  completeLearningNode,
  extendLearningSession,
  getLearningSession,
  replanLearningSession,
} from './learningApi'
import { getRemainingTimeSeconds } from './learningSelectors'

type SessionView =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; session: LearningSession }

type StoredView = { sessionId: string; view: SessionView }
type MutationResult = LearningSession | ReplanResponse

type CompleteOptions = Omit<CompleteNodeRequest, 'goal_version' | 'graph_version'>
type ReplanOptions = Omit<ReplanRequest, 'goal_version' | 'graph_version'>
type ExtendOptions = Omit<ExtendRequest, 'goal_version'>

function getErrorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'Unable to update this learning session.'
}

function getSessionFromResult(result: MutationResult): LearningSession {
  return 'session' in result ? result.session : result
}

export function useLearningSession(sessionId: string | null) {
  const [stored, setStored] = useState<StoredView>({
    sessionId: sessionId ?? '',
    view: { status: 'loading' },
  })
  const [isMutating, setIsMutating] = useState(false)
  const [mutationError, setMutationError] = useState<string | null>(null)
  const mountedRef = useRef(false)
  const sessionRef = useRef<{ sessionId: string; session: LearningSession } | null>(null)
  const activeReadRef = useRef<AbortController | null>(null)
  const activeMutationRef = useRef<AbortController | null>(null)
  const mutationLockedRef = useRef(false)
  const responseVersionRef = useRef(0)

  const refresh = useCallback(async (
    recoveringMutation = false,
  ): Promise<LearningSession | undefined> => {
    if (mutationLockedRef.current && !recoveringMutation) return
    if (!sessionId) {
      setStored({ sessionId: '', view: { status: 'error', message: 'A session ID is required.' } })
      return
    }

    activeReadRef.current?.abort()
    const controller = new AbortController()
    activeReadRef.current = controller
    const responseVersion = ++responseVersionRef.current

    setStored({ sessionId, view: { status: 'loading' } })

    if (!recoveringMutation) {
      setIsMutating(false)
    }

    setMutationError(null)

    try {
      const session = await getLearningSession(sessionId, controller.signal)
      if (
        !controller.signal.aborted &&
        mountedRef.current &&
        responseVersion === responseVersionRef.current
      ) {
        sessionRef.current = { sessionId, session }
        setStored({ sessionId, view: { status: 'ready', session } })
        return session
      }
    } catch (error) {
      if (controller.signal.aborted || !mountedRef.current) return
      if (responseVersion === responseVersionRef.current) {
        sessionRef.current = null
        setStored({ sessionId, view: { status: 'error', message: getErrorMessage(error) } })
      }
    } finally {
      if (activeReadRef.current === controller) activeReadRef.current = null
    }
  }, [sessionId])

  useEffect(() => {
    mountedRef.current = true
    mutationLockedRef.current = false
    const initialLoad = window.setTimeout(() => void refresh(), 0)

    return () => {
      window.clearTimeout(initialLoad)
      mountedRef.current = false
      activeReadRef.current?.abort()
      activeMutationRef.current?.abort()
      activeReadRef.current = null
      activeMutationRef.current = null
    }
  }, [refresh])

  const runMutation = useCallback(async (
    perform: (session: LearningSession, signal: AbortSignal) => Promise<MutationResult>,
    allowExpired = false,
  ) => {
    if (!sessionId || mutationLockedRef.current) return

    const current = sessionRef.current
    if (!current || current.sessionId !== sessionId) return

    if (
      current.session.status === 'completed' ||
      (
        !allowExpired &&
        (
          current.session.status !== 'active' ||
          getRemainingTimeSeconds(current.session) === 0
        )
      )
    ) {
      setMutationError('This learning session is no longer active.')
      return
    }

    mutationLockedRef.current = true
    setIsMutating(true)
    setMutationError(null)
    activeReadRef.current?.abort()
    const controller = new AbortController()
    activeMutationRef.current = controller
    const responseVersion = ++responseVersionRef.current

    try {
      const result = await perform(current.session, controller.signal)
      const session = getSessionFromResult(result)
      if (
        !controller.signal.aborted &&
        mountedRef.current &&
        sessionId === current.sessionId &&
        responseVersion === responseVersionRef.current
      ) {
        sessionRef.current = { sessionId, session }
        setStored({ sessionId, view: { status: 'ready', session } })
        return result
      }
    } catch (error) {
      if (controller.signal.aborted || !mountedRef.current) return

      if (
        error instanceof ApiRequestError &&
        error.status === 409 &&
        ['STALE_GOAL_VERSION', 'STALE_GRAPH_VERSION'].includes(error.code)
      ) {
        await refresh(true)
      } else {
        setMutationError(getErrorMessage(error))
      }
    } finally {
      if (activeMutationRef.current === controller) {
        activeMutationRef.current = null
        mutationLockedRef.current = false

        if (mountedRef.current) {
          setIsMutating(false)
        }
      }
    }
  }, [refresh, sessionId])

  const completeNode = useCallback((nodeId: string, options: CompleteOptions = {}) =>
    runMutation((session, signal) => completeLearningNode(session.session_id, nodeId, {
      ...options,
      goal_version: session.contract.goal_version,
      graph_version: session.graph.graph_version,
    }, signal)),
  [runMutation])

  const replan = useCallback((options: ReplanOptions) =>
    runMutation((session, signal) => replanLearningSession(session.session_id, {
      ...options,
      goal_version: session.contract.goal_version,
      graph_version: session.graph.graph_version,
    }, signal)),
  [runMutation])

  const extend = useCallback((options: ExtendOptions) =>
    runMutation((session, signal) => extendLearningSession(session.session_id, {
      ...options,
      goal_version: session.contract.goal_version,
    }, signal), true),
  [runMutation])

  const view = stored.sessionId === (sessionId ?? '')
    ? stored.view
    : { status: 'loading' as const }

  return {
    ...view,
    refresh,
    completeNode,
    replan,
    extend,
    isMutating,
    mutationError,
  }
}

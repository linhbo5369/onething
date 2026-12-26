import { useEffect, useRef, useState } from 'react'
import type { LessonContent } from '../../shared/api/types'
import { getLearningLesson } from './learningApi'

export type LearningLessonState =
  | { status: 'unavailable' }
  | { status: 'loading' }
  | { status: 'success'; lesson: LessonContent }
  | { status: 'error'; message: string }

interface UseLearningLessonOptions {
  sessionId: string
  nodeId: string | null
  eligible: boolean
  active: boolean
  goalVersion: number
  graphVersion: number
}

export function useLearningLesson({
  sessionId,
  nodeId,
  eligible,
  active,
  goalVersion,
  graphVersion,
}: UseLearningLessonOptions) {
  const [retryVersion, setRetryVersion] = useState(0)
  const [stored, setStored] = useState<{ key: string; state: LearningLessonState } | null>(null)
  const requestVersionRef = useRef(0)
  const canLoad = Boolean(nodeId && eligible && active)
  const requestKey = `${sessionId}:${nodeId ?? ''}:${goalVersion}:${graphVersion}:${retryVersion}`

  useEffect(() => {
    const requestVersion = ++requestVersionRef.current
    if (!nodeId || !eligible || !active) return

    const controller = new AbortController()

    void getLearningLesson(sessionId, nodeId, controller.signal)
      .then(lesson => {
        if (controller.signal.aborted || requestVersion !== requestVersionRef.current) return
        if (lesson.node_id !== nodeId) {
          throw new Error('The returned lesson does not match the selected learning node.')
        }
        setStored({ key: requestKey, state: { status: 'success', lesson } })
      })
      .catch(error => {
        if (controller.signal.aborted || requestVersion !== requestVersionRef.current) return
        setStored({
          key: requestKey,
          state: {
            status: 'error',
            message: error instanceof Error ? error.message : 'Unable to load this lesson.',
          },
        })
      })

    return () => {
      controller.abort()
    }
  }, [active, eligible, graphVersion, goalVersion, nodeId, requestKey, retryVersion, sessionId])

  const state = !canLoad
    ? { status: 'unavailable' as const }
    : stored?.key === requestKey
      ? stored.state
      : { status: 'loading' as const }

  return {
    ...state,
    retry: () => setRetryVersion(version => version + 1),
  } as LearningLessonState & { retry: () => void }
}

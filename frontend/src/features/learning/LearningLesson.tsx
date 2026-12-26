import type { KnowledgeNode } from '../../shared/api/types'
import { useLearningLesson } from './useLearningLesson'
import { LessonText } from './LessonText'

interface LearningLessonProps {
  sessionId: string
  node: KnowledgeNode | null
  eligible: boolean
  active: boolean
  goalVersion: number
  graphVersion: number
  isMutating: boolean
  onComplete: (nodeId: string) => void | Promise<void>
}

function getNodeStatus(status: KnowledgeNode['status']) {
  switch (status) {
    case 'active': return 'In progress'
    case 'completed': return 'Completed'
    case 'pending': return 'Available'
    case 'skipped': return 'Deferred'
  }
}

export function LearningLesson({
  sessionId,
  node,
  eligible,
  active,
  goalVersion,
  graphVersion,
  isMutating,
  onComplete,
}: LearningLessonProps) {
  const lessonState = useLearningLesson({
    sessionId,
    nodeId: node?.node_id ?? null,
    eligible,
    active,
    goalVersion,
    graphVersion,
  })

  const canComplete = Boolean(
    node && eligible && active && lessonState.status === 'success' &&
    node.status !== 'completed' && node.status !== 'skipped' && !isMutating,
  )

  return (
    <section className="min-w-0 rounded-gadget bg-surface-container-lowest p-5 sm:p-6 lg:col-span-5" aria-labelledby="current-lesson-title">
      {node ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-secondary">Current learning node</p>
            <span className="rounded-full bg-surface-container-low px-3 py-1 text-xs font-medium text-on-surface-variant">
              {getNodeStatus(node.status)} · {node.estimated_minutes} min
            </span>
          </div>
          <h2 id="current-lesson-title" className="mt-2 font-display text-2xl font-bold text-on-surface">{lessonState.status === 'success' ? lessonState.lesson.title : node.title}</h2>

          {lessonState.status === 'loading' && (
            <p className="mt-4 text-on-surface-variant" role="status">Loading lesson…</p>
          )}
          {lessonState.status === 'unavailable' && (
            <p className="mt-4 text-on-surface-variant">
              {node.status === 'completed'
                ? 'This completed lesson is available to review when the session is active.'
                : 'This lesson is unavailable because the session is not active or this node cannot be opened.'}
            </p>
          )}
          {lessonState.status === 'error' && (
            <div className="mt-4" role="alert">
              <p className="text-on-surface-variant">{lessonState.message}</p>
              <button
                className="mt-3 cursor-pointer rounded-full bg-secondary-container px-4 py-2 text-sm font-semibold text-on-secondary-container transition-colors duration-150 hover:bg-pastel-aqua focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                onClick={lessonState.retry}
                type="button"
              >
                Try again
              </button>
            </div>
          )}
          {lessonState.status === 'success' && (
            <>
              <p className="mt-4 break-words whitespace-pre-wrap text-sm leading-relaxed text-on-surface-variant">
                <LessonText text={lessonState.lesson.explanation} />
              </p>
              {lessonState.lesson.examples.length > 0 && (
                <div className="mt-6 space-y-3">
                  <h3 className="font-display text-base font-semibold text-on-surface">
                    Examples
                  </h3>

                  {lessonState.lesson.examples.map((example, index) => (
                    <div
                      key={`${index}-${example}`}
                      className="min-w-0 overflow-hidden rounded-tile bg-surface-container-low"
                    >
                      <p className="px-4 pt-3 text-xs font-medium text-on-surface-variant">
                        Example {index + 1}
                      </p>

                      <pre
                        className="overflow-x-auto whitespace-pre p-4 font-mono text-sm leading-relaxed text-on-surface"
                        aria-label={`Example ${index + 1}`}
                      >
                        <code>{example}</code>
                      </pre>
                    </div>
                  ))}
                </div>
              )}
              {lessonState.lesson.key_takeaways.length > 0 && (
                <div className="mt-6 rounded-tile bg-secondary-container p-4">
                  <h3 className="font-display text-base font-semibold text-on-secondary-container">
                    Key takeaways
                  </h3>
                  <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-relaxed text-on-secondary-container">
                    {lessonState.lesson.key_takeaways.map((takeaway, index) => (
                      <li key={`${index}-${takeaway}`}>
                        <LessonText text={takeaway} />
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}

          <div className="mt-6 flex flex-wrap items-center gap-3">
            {node.status === 'completed' ? (
              <p className="text-sm font-semibold text-success">Completed · available to review</p>
            ) : (
              <button
                className="cursor-pointer rounded-full bg-primary px-5 py-3 text-sm font-semibold text-on-primary transition-colors duration-150 hover:bg-on-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50"
                disabled={!canComplete}
                onClick={() => node && void onComplete(node.node_id)}
                type="button"
              >
                {isMutating ? 'Updating…' : 'Mark as complete'}
              </button>
            )}
          </div>
        </>
      ) : (
        <>
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-secondary">Current learning node</p>
          <p id="current-lesson-title" className="mt-3 text-on-surface-variant">There are no learning nodes available in this session.</p>
        </>
      )}
    </section>
  )
}

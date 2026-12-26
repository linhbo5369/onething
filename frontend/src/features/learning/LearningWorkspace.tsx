import { Link, useSearchParams } from 'react-router-dom'
import { getRemainingTimeSeconds, getRequiredNodeProgress, getSelectedNode } from './learningSelectors'
import { useLearningSession } from './useLearningSession'

function HomeLink() {
  return (
    <Link
      className="inline-flex cursor-pointer items-center rounded-full px-4 py-2 text-sm font-semibold text-on-surface-variant transition-colors duration-150 hover:bg-secondary-container hover:text-on-secondary-container focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      to="/"
    >
      Back to Home
    </Link>
  )
}

export function LearningWorkspace() {
  const [searchParams] = useSearchParams()
  const sessionId = searchParams.get('session_id')?.trim() || null
  const sessionState = useLearningSession(sessionId)

  if (!sessionId) {
    return (
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 py-12 sm:px-8 sm:py-16">
        <HomeLink />
        <section className="mt-8 rounded-gadget bg-surface-container-lowest p-6 shadow-sm sm:p-8">
          <h1 className="font-display text-3xl font-bold tracking-tight text-on-surface">Learning Workspace</h1>
          <p className="mt-3 text-on-surface-variant">No learning session was specified. Open a session link that includes a session_id.</p>
        </section>
      </main>
    )
  }

  if (sessionState.status === 'loading') {
    return (
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 py-12 sm:px-8 sm:py-16">
        <HomeLink />
        <p className="mt-8 text-on-surface-variant" role="status">Loading your learning session…</p>
      </main>
    )
  }

  if (sessionState.status === 'error') {
    return (
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 py-12 sm:px-8 sm:py-16">
        <HomeLink />
        <section className="mt-8 rounded-gadget bg-error-container p-6 text-on-error-container" role="alert">
          <h1 className="font-display text-2xl font-bold">We couldn’t load this session</h1>
          <p className="mt-2">{sessionState.message}</p>
          <button
            className="mt-5 cursor-pointer rounded-full bg-surface-container-lowest px-4 py-2 text-sm font-semibold text-on-surface transition-colors duration-150 hover:bg-surface-container focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            onClick={() => void sessionState.refresh()}
            type="button"
          >
            Try again
          </button>
        </section>
      </main>
    )
  }

  const { session } = sessionState
  const expired = session.status === 'expired' || getRemainingTimeSeconds(session) === 0
  const completed = session.status === 'completed'
  const progress = getRequiredNodeProgress(session)
  const selectedNode = getSelectedNode(session)
  const status = completed ? 'Completed' : expired ? 'Expired' : 'In progress'

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 py-12 sm:px-8 sm:py-16">
      <HomeLink />
      <div className="mt-8 flex flex-col gap-6">
        <section className="rounded-gadget bg-surface-container-lowest p-6 shadow-sm sm:p-8">
          <p className="text-sm font-semibold tracking-wide text-secondary">ONE THING AT A TIME</p>
          <h1 className="mt-2 font-display text-3xl font-bold tracking-tight text-on-surface sm:text-4xl">Learning Workspace</h1>
          <p className="mt-5 text-sm font-semibold uppercase tracking-wide text-on-surface-variant">Your agreed goal</p>
          <p className="mt-2 max-w-3xl text-lg text-on-surface">{session.contract.agreed_goal}</p>
          <div className="mt-6 flex flex-wrap items-center gap-3">
            <span className={`rounded-full px-3 py-1 text-sm font-semibold ${completed ? 'bg-success text-on-success' : expired ? 'bg-warning text-on-warning' : 'bg-secondary-container text-on-secondary-container'}`}>
              Session {status.toLowerCase()}
            </span>
            <span className="text-sm text-on-surface-variant">{progress.completed} of {progress.total} required learning nodes complete</span>
          </div>
        </section>

        {completed ? (
          <section className="rounded-gadget bg-success/10 p-6 sm:p-8">
            <h2 className="font-display text-2xl font-bold text-on-surface">Session complete</h2>
            <p className="mt-2 text-on-surface-variant">Your learning session has ended. Your progress remains available for review.</p>
          </section>
        ) : expired ? (
          <section className="rounded-gadget bg-warning/20 p-6 sm:p-8">
            <h2 className="font-display text-2xl font-bold text-on-surface">Session time has ended</h2>
            <p className="mt-2 text-on-surface-variant">This session has expired. Extend your session to continue learning or review completed lessons.</p>
          </section>
        ) : (
          <section className="rounded-gadget bg-surface-container-low p-6 sm:p-8">
            <p className="text-sm font-semibold tracking-wide text-secondary">CURRENT LEARNING NODE</p>
            {selectedNode ? (
              <>
                <h2 className="mt-2 font-display text-2xl font-bold text-on-surface">{selectedNode.title}</h2>
                <p className="mt-3 max-w-3xl text-on-surface-variant">{selectedNode.description}</p>
                {selectedNode.status === 'completed' && (
                  <p className="mt-4 text-sm font-semibold text-success">Completed · available to review</p>
                )}
              </>
            ) : (
              <p className="mt-3 text-on-surface-variant">There are no learning nodes available in this session.</p>
            )}
          </section>
        )}

        {sessionState.mutationError && <p className="text-sm text-error" role="alert">{sessionState.mutationError}</p>}
      </div>
    </main>
  )
}

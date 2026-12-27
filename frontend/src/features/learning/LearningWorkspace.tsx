import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import type { KnowledgeNode, ProofOfLearning } from '../../shared/api/types'
import { readLatestSessionId, rememberSessionId, rememberRecordId } from '../../shared/api/learningHistory'
import { KnowledgeGraph } from './KnowledgeGraph'
import { LearningGPS } from './LearningGPS'
import { LearningLesson } from './LearningLesson'
import { LearningAssessment } from './LearningAssessment'
import { SessionTimer } from './SessionTimer'
import { getRemainingTimeSeconds, getRequiredNodeProgress, getSelectedNode, isNodeEligible } from './learningSelectors'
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
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const sessionId = searchParams.get('session_id')?.trim() || readLatestSessionId()
  const sessionState = useLearningSession(sessionId)
  const [selection, setSelection] = useState<{ sessionId: string; nodeId: string } | null>(null)
  const selectionRef = useRef(selection)
  const loadedSessionId = sessionState.status === 'ready'
    ? sessionState.session.session_id
    : null

  useEffect(() => {
    if (loadedSessionId) rememberSessionId(loadedSessionId)
  }, [loadedSessionId])

  function selectNode(nextSelection: { sessionId: string; nodeId: string } | null) {
    selectionRef.current = nextSelection
    setSelection(nextSelection)
  }

  if (!sessionId) {
    return (
      <main className="mx-auto flex w-full max-w-[1200px] flex-1 flex-col px-6 py-8 sm:px-8">
        <HomeLink />
        <p className="mt-6 text-on-surface-variant">No learning session was specified. Open a session link that includes a session_id.</p>
      </main>
    )
  }

  if (sessionState.status === 'loading') {
    return (
      <main className="mx-auto flex w-full max-w-[1200px] flex-1 flex-col px-6 py-8 sm:px-8">
        <HomeLink />
        <p className="mt-6 text-on-surface-variant" role="status">Loading your learning session…</p>
      </main>
    )
  }

  if (sessionState.status === 'error') {
    return (
      <main className="mx-auto flex w-full max-w-[1200px] flex-1 flex-col px-6 py-8 sm:px-8">
        <HomeLink />
        <section className="mt-6 rounded-gadget bg-error-container p-6 text-on-error-container" role="alert">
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
  async function handleAssessed(proof: ProofOfLearning) {
    if (
      proof.session_id !== session.session_id ||
      proof.challenge_id !== session.challenge.challenge_id ||
      proof.goal_version !== session.contract.goal_version
    ) {
      return
    }

    rememberRecordId(proof.record_id)

    if (proof.status !== 'passed') {
      return
    }

    const latestSession = await sessionState.refresh()

    if (
      latestSession?.status === 'completed' &&
      latestSession.session_id === proof.session_id &&
      latestSession.contract.goal_version === proof.goal_version &&
      latestSession.challenge.challenge_id === proof.challenge_id
    ) {
      navigate(
        `/record?record_id=${encodeURIComponent(proof.record_id)}`
      )
    }
  }
  const expired = session.status === 'expired' || getRemainingTimeSeconds(session) === 0
  const completed = session.status === 'completed'
  const progress = getRequiredNodeProgress(session)
  const requestedNodeId = selection?.sessionId === sessionId ? selection.nodeId : null
  const selectedNode = session.graph.nodes.find(node => node.node_id === requestedNodeId && isNodeEligible(node, session.graph.nodes)) ?? getSelectedNode(session)
  const status = completed ? 'Completed' : expired ? 'Expired' : 'In progress'

  return (
    <main className="mx-auto w-full max-w-[1440px] flex-1 px-5 py-6 sm:px-8 lg:px-12">
      <header className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-secondary">
            One thing at a time · {status}
          </p>

          <h1 className="mt-2 break-words font-display text-2xl font-bold tracking-tight text-on-surface sm:text-3xl">
            {session.contract.topic}
          </h1>

          <p className="mt-2 max-w-3xl text-sm leading-relaxed text-on-surface-variant">
            {session.contract.agreed_goal}
          </p>

          <div className="mt-3 inline-flex items-center gap-2 rounded-full bg-secondary-container px-3 py-1.5 text-xs font-medium text-on-secondary-container">
            <span className="size-2 rounded-full bg-secondary" />
            {progress.completed} of {progress.total} required learning nodes complete
          </div>
        </div>

        <div className="shrink-0">
          <HomeLink />
        </div>
      </header>

      <div className="grid grid-cols-1 items-stretch gap-4 lg:grid-cols-[24fr_32fr_44fr]">
        <div className="flex min-w-0 flex-col">
          <SessionTimer
            session={session}
            isMutating={sessionState.isMutating}
            onExtend={sessionState.extend}
          />
        </div>
        <div className="flex min-w-0 flex-col">
          <LearningGPS
            session={session}
            isMutating={sessionState.isMutating}
            onReplan={sessionState.replan}
            onExtend={sessionState.extend}
          />
        </div>
        <div className="flex min-w-0 flex-col">
          <KnowledgeGraph
            nodes={session.graph.nodes}
            selectedNodeId={selectedNode?.node_id ?? null}
            onSelectNode={(node: KnowledgeNode) => selectNode({ sessionId, nodeId: node.node_id })}
          />
        </div>
      </div>

      <div className="mt-6 grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
        {completed ? (
          <section className="min-w-0 rounded-gadget bg-surface-container-lowest p-6 sm:p-8 lg:col-span-5" aria-labelledby="current-lesson-title">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-success">Session complete</p>
            <h2 id="current-lesson-title" className="mt-2 font-display text-2xl font-bold text-on-surface">Your progress is ready to review</h2>
            <p className="mt-3 text-on-surface-variant">Your learning session has ended. Your progress remains available for review.</p>
          </section>
        ) : expired ? (
          <section className="min-w-0 rounded-gadget bg-surface-container-lowest p-6 sm:p-8 lg:col-span-5" aria-labelledby="current-lesson-title">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-warning">Session paused</p>
            <h2 id="current-lesson-title" className="mt-2 font-display text-2xl font-bold text-on-surface">Session time has ended</h2>
            <p className="mt-3 text-on-surface-variant">Extend your session above to continue learning or review completed lessons.</p>
          </section>
        ) : (
          <LearningLesson
            sessionId={sessionId}
            node={selectedNode}
            eligible={Boolean(selectedNode && isNodeEligible(selectedNode, session.graph.nodes))}
            active={session.status === 'active' && !expired}
            goalVersion={session.contract.goal_version}
            graphVersion={session.graph.graph_version}
            isMutating={sessionState.isMutating}
            onComplete={async nodeId => {
              if (selectedNode?.node_id !== nodeId || selectedNode.status === 'completed' || sessionState.isMutating) return
              const result = await sessionState.completeNode(nodeId)
              if (!result) return
              const updatedSession = 'session' in result ? result.session : result
              const nextNode = getSelectedNode(updatedSession)
              const currentSelection = selectionRef.current
              const selectedAtCompletion = currentSelection?.sessionId === sessionId
                ? currentSelection.nodeId
                : nodeId
              if (selectedAtCompletion === nodeId) {
                selectNode(nextNode ? { sessionId, nodeId: nextNode.node_id } : null)
              }
            }}
          />
        )}

        <LearningAssessment
          session={session}
          expired={expired}
          onAssessed={handleAssessed}
        />
      </div>

      {sessionState.mutationError && <p className="mt-4 text-sm text-error" role="alert">{sessionState.mutationError}</p>}
    </main>
  )
}

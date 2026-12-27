import { useState } from 'react'
import type { LearningSession, ReplanResponse } from '../../shared/api/types'

interface LearningGPSProps {
  session: LearningSession
  isMutating: boolean
  onReplan: (options: {
    trigger: 'manual' | 'difficulty'
    node_id?: string
    mastery_estimate?: number
    remaining_minutes?: number
  }) => Promise<unknown>
  onExtend: (options: { extra_minutes: number }) => Promise<unknown>
}

const OUTCOME_LABELS: Record<ReplanResponse['outcome'], string> = {
  replanned: 'Replanned',
  unchanged: 'Plan unchanged',
  needs_negotiation: 'More time needed',
}

function isReplanResponse(value: unknown): value is ReplanResponse {
  return Boolean(value && typeof value === 'object' && 'outcome' in value && 'session' in value)
}

export function LearningGPS({ session, isMutating, onReplan, onExtend }: LearningGPSProps) {
  const [remainingMinutes, setRemainingMinutes] = useState('')
  const [result, setResult] = useState<ReplanResponse | null>(null)
  const [requestError, setRequestError] = useState<string | null>(null)
  const canReplan = session.status === 'active'
  const activeNode = session.graph.nodes.find(node => node.node_id === session.current_node_id) ??
    session.graph.nodes.find(node => node.status === 'active')

  async function requestReplan(trigger: 'manual' | 'difficulty') {
    if (isMutating || !canReplan) return
    const budget = remainingMinutes.trim() === '' ? undefined : Number(remainingMinutes)
    if (budget !== undefined && (!Number.isInteger(budget) || budget < 1)) {
      setRequestError('Enter a whole number of minutes greater than zero.')
      return
    }
    setRequestError(null)
    const response = await onReplan({
      trigger,
      ...(trigger === 'difficulty' && activeNode ? {
        node_id: activeNode.node_id,
        mastery_estimate: Math.max(0, Math.round((activeNode.mastery_estimate - 0.2) * 100) / 100),
      } : {}),
      ...(budget === undefined ? {} : { remaining_minutes: budget }),
    })
    setResult(isReplanResponse(response) ? response : null)
  }

  async function acceptSuggestedExtension() {
    if (!result || result.outcome !== 'needs_negotiation' || isMutating || result.suggested_extra_minutes <= 0) return
    await onExtend({ extra_minutes: result.suggested_extra_minutes })
    setResult(null)
  }

  return (
    <section className="flex h-full min-w-0 flex-col rounded-gadget bg-secondary-container p-5 lg:p-6" aria-labelledby="learning-gps-title">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-on-secondary-container">Learning GPS</p>
          <h2 id="learning-gps-title" className="mt-2 font-display text-lg font-bold tracking-tight text-on-secondary-container">Stay on your path</h2>
        </div>
        <span className="shrink-0 rounded-full bg-white/60 px-3 py-1 font-mono text-xs text-on-secondary-container">Graph v{session.graph.graph_version}</span>
      </div>
      <label className="mt-4 block text-xs font-medium text-on-secondary-container" htmlFor="gps-time-budget">Replanning budget (optional)</label>
      <div className="mt-1 flex items-center gap-2">
        <input
          id="gps-time-budget"
          className="min-w-0 flex-1 rounded-full bg-white/70 px-3 py-2 text-sm text-on-surface outline-none placeholder:text-on-surface-variant focus-visible:outline-2 focus-visible:outline-secondary"
          type="number"
          min="1"
          step="1"
          inputMode="numeric"
          placeholder="Use remaining time"
          value={remainingMinutes}
          onChange={event => setRemainingMinutes(event.target.value)}
          disabled={isMutating || !canReplan}
        />
        <span className="text-xs text-on-secondary-container">minutes</span>
      </div>
      <p className="mt-2 text-xs leading-relaxed text-on-secondary-container">Replans your path without changing the deadline.</p>
      {requestError && <p className="mt-2 text-xs text-error" role="alert">{requestError}</p>}
      <div className="mt-auto flex flex-wrap gap-2 pt-4">
        <button
          className="cursor-pointer rounded-full bg-pastel-aqua px-4 py-2.5 text-sm font-semibold text-on-pastel-aqua transition-colors duration-150 hover:bg-tertiary-container focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-secondary disabled:cursor-not-allowed disabled:opacity-50"
          type="button"
          disabled={isMutating || !canReplan}
          onClick={() => void requestReplan('manual')}
        >
          {isMutating ? 'Updating…' : 'Replan'}
        </button>
        <button
          className="cursor-pointer rounded-full bg-white/80 px-4 py-2.5 text-sm font-semibold text-on-secondary-container transition-colors duration-150 hover:bg-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-secondary disabled:cursor-not-allowed disabled:opacity-50"
          disabled={isMutating || !canReplan || !activeNode}
          onClick={() => void requestReplan('difficulty')}
        >
          This feels difficult
        </button>
      </div>
      {result && (
        <div className="mt-4 rounded-tile bg-white/60 p-3 text-sm text-on-secondary-container" aria-live="polite">
          <p className="font-semibold">{OUTCOME_LABELS[result.outcome]}</p>
          <p className="mt-1">{result.reason}</p>
          {result.skipped_node_ids.length > 0 && (
            <p className="mt-2"><span className="font-semibold">Deferred:</span> {result.skipped_node_ids.map(id => session.graph.nodes.find(node => node.node_id === id)?.title ?? id).join(', ')}</p>
          )}
          {result.outcome === 'needs_negotiation' && result.suggested_extra_minutes > 0 && (
            <button
              className="mt-3 cursor-pointer rounded-full bg-primary px-4 py-2 text-xs font-semibold text-on-primary transition-colors duration-150 hover:bg-on-surface disabled:cursor-not-allowed disabled:opacity-50"
              type="button"
              disabled={isMutating || session.status === 'completed'}
              onClick={() => void acceptSuggestedExtension()}
            >
              Add suggested {result.suggested_extra_minutes} min
            </button>
          )}
        </div>
      )}
    </section>
  )
}

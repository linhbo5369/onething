import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { LearningSession, ReplanResponse } from '../../shared/api/types'
import { LearningGPS } from './LearningGPS'

function makeSession(): LearningSession {
  return {
    session_id: 'session-1',
    contract: { contract_id: 'contract-1', contract_version: 1, goal_version: 2, topic: 'Git', agreed_goal: 'Learn Git', time_budget_minutes: 30, assessment_reserve_minutes: 8, required_node_ids: ['repo'], challenge_id: 'challenge-1', success_criteria: [] },
    graph: { contract_id: 'contract-1', goal_version: 2, graph_version: 7, nodes: [{ node_id: 'repo', title: 'Repositories', description: 'Learn repos.', estimated_minutes: 4, prerequisite_ids: [], importance: 1, mastery_estimate: 0, required: true, status: 'active', evidence_ids: [] }, { node_id: 'branch', title: 'Branches', description: 'Learn branches.', estimated_minutes: 4, prerequisite_ids: ['repo'], importance: 1, mastery_estimate: 0, required: false, status: 'pending', evidence_ids: [] }] },
    challenge: { challenge_id: 'challenge-1', type: 'git', title: 'Practice', instructions: '', success_criteria: [], mcq: null },
    source: 'fixture', status: 'active', started_at: new Date(0).toISOString(), deadline_at: new Date(120_000).toISOString(), remaining_seconds: 120,
    current_node_id: 'repo', evidence_ids: [],
  }
}

function response(outcome: ReplanResponse['outcome']): ReplanResponse {
  return { session: makeSession(), outcome, reason: `Backend says ${outcome}.`, skipped_node_ids: outcome === 'replanned' ? ['branch'] : [], suggested_extra_minutes: outcome === 'needs_negotiation' ? 12 : 0 }
}

afterEach(cleanup)

describe('LearningGPS', () => {
  it('sends difficulty and a reduced budget without changing the session deadline, showing backend details', async () => {
    const replan = vi.fn().mockResolvedValue(response('replanned'))
    const session = makeSession()
    session.graph.nodes[0].mastery_estimate = 0.6
    render(<LearningGPS session={session} isMutating={false} onReplan={replan} onExtend={vi.fn()} />)
    fireEvent.change(screen.getByLabelText(/Replanning budget/), { target: { value: '5' } })
    fireEvent.click(screen.getByRole('button', { name: 'This feels difficult' }))
    await waitFor(() => expect(replan).toHaveBeenCalledWith({ trigger: 'difficulty', node_id: 'repo', mastery_estimate: 0.4, remaining_minutes: 5 }))
    expect(session.deadline_at).toBe(new Date(120_000).toISOString())
    expect(await screen.findByText('Replanned')).toBeTruthy()
    expect(screen.getByText('Backend says replanned.')).toBeTruthy()
    expect(
      screen.getByText('Deferred:').parentElement?.textContent
    ).toContain('Deferred: Branches')
    expect(screen.getByText('Graph v7')).toBeTruthy()
  })

  it.each([0, 0.1] as const)('clamps difficulty mastery from %s to zero', async mastery => {
    const replan = vi.fn().mockResolvedValue(response('unchanged'))
    const session = makeSession()
    session.graph.nodes[0].mastery_estimate = mastery
    render(<LearningGPS session={session} isMutating={false} onReplan={replan} onExtend={vi.fn()} />)
    fireEvent.click(screen.getByRole('button', { name: 'This feels difficult' }))
    await waitFor(() => expect(replan).toHaveBeenCalledWith({ trigger: 'difficulty', node_id: 'repo', mastery_estimate: 0 }))
  })

  it('does not send a mastery estimate for manual replan', async () => {
    const replan = vi.fn().mockResolvedValue(response('unchanged'))
    render(<LearningGPS session={makeSession()} isMutating={false} onReplan={replan} onExtend={vi.fn()} />)
    fireEvent.click(screen.getByRole('button', { name: 'Replan' }))
    await waitFor(() => expect(replan).toHaveBeenCalledWith({ trigger: 'manual' }))
  })

  it.each(['unchanged', 'needs_negotiation'] as const)('renders the actual %s outcome', async outcome => {
    const replan = vi.fn().mockResolvedValue(response(outcome))
    render(<LearningGPS session={makeSession()} isMutating={false} onReplan={replan} onExtend={vi.fn()} />)
    fireEvent.click(screen.getByRole('button', { name: 'Replan' }))
    expect(await screen.findByText(outcome === 'unchanged' ? 'Plan unchanged' : 'More time needed')).toBeTruthy()
    expect(screen.getByText(`Backend says ${outcome}.`)).toBeTruthy()
    if (outcome === 'needs_negotiation') expect(screen.getByRole('button', { name: 'Add suggested 12 min' })).toBeTruthy()
  })

  it('offers only the backend-suggested extension and guards invalid and overlapping mutations', async () => {
    const extend = vi.fn().mockResolvedValue(undefined)
    const replan = vi.fn().mockResolvedValue(response('needs_negotiation'))
    const { rerender } = render(<LearningGPS session={makeSession()} isMutating={false} onReplan={replan} onExtend={extend} />)
    fireEvent.click(screen.getByRole('button', { name: 'Replan' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Add suggested 12 min' }))
    await waitFor(() => expect(extend).toHaveBeenCalledWith({ extra_minutes: 12 }))
    fireEvent.change(screen.getByLabelText(/Replanning budget/), { target: { value: '0' } })
    fireEvent.click(screen.getByRole('button', { name: 'Replan' }))
    expect(
      (await screen.findByRole('alert')).textContent
    ).toContain('greater than zero')
    rerender(<LearningGPS session={makeSession()} isMutating={true} onReplan={replan} onExtend={extend} />)
    expect(
      (screen.getByRole('button', { name: 'Updating…' }) as HTMLButtonElement).disabled
    ).toBe(true)
  })
})

import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { LearningSession } from '../../shared/api/types'
import { SessionTimer } from './SessionTimer'

function makeSession(overrides: Partial<LearningSession> = {}): LearningSession {
  return {
    session_id: 'session-1',
    contract: {
      contract_id: 'contract-1', contract_version: 1, goal_version: 1,
      topic: 'Git', agreed_goal: 'Learn Git', time_budget_minutes: 30,
      assessment_reserve_minutes: 8, required_node_ids: [], challenge_id: 'challenge-1', success_criteria: [],
    },
    graph: { contract_id: 'contract-1', goal_version: 1, graph_version: 4, nodes: [] },
    challenge: { challenge_id: 'challenge-1', type: 'git', title: 'Practice', instructions: '', success_criteria: [], mcq: null },
    source: 'fixture', status: 'active', started_at: new Date(0).toISOString(),
    deadline_at: new Date(120_000).toISOString(), remaining_seconds: 9999,
    current_node_id: null, evidence_ids: [], ...overrides,
  }
}

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('SessionTimer', () => {
  it('uses the deadline, ticks once per second and displays the assessment reserve', () => {
    vi.useFakeTimers()
    vi.setSystemTime(0)
    const { unmount } = render(<SessionTimer session={makeSession()} isMutating={false} onExtend={vi.fn()} />)
    expect(screen.getByRole('timer').textContent).toContain('02:00')
    expect(screen.getByText('8 min reserved for assessment')).toBeTruthy()
    act(() => vi.advanceTimersByTime(1000))
    expect(screen.getByRole('timer').textContent).toContain('01:59')
    unmount()
    expect(vi.getTimerCount()).toBe(0)
  })

  it('allows extension while expired and disables it during overlapping mutations', () => {
    const extend = vi.fn()
    const expired = makeSession({ status: 'expired', deadline_at: new Date(0).toISOString() })
    const { rerender } = render(<SessionTimer session={expired} isMutating={false} onExtend={extend} />)
    expect(screen.getByRole('timer').textContent).toContain('00:00')
    fireEvent.click(screen.getByRole('button', { name: 'Extend +15m' }))
    expect(extend).toHaveBeenCalledWith({ extra_minutes: 15 })
    rerender(<SessionTimer session={expired} isMutating={true} onExtend={extend} />)
    expect(
  (screen.getByRole('button', { name: 'Updating…' }) as HTMLButtonElement).disabled
).toBe(true)
  })

  it('stops the countdown for completed sessions', () => {
    vi.useFakeTimers()
    vi.setSystemTime(0)
    render(
      <SessionTimer
        session={makeSession({
          status: 'completed',
          remaining_seconds: 120,
        })}
        isMutating={false}
        onExtend={vi.fn()}
      />
    )
    act(() => vi.advanceTimersByTime(5000))
    expect(screen.getByRole('timer').textContent).toContain('02:00')
    expect(vi.getTimerCount()).toBe(0)
  })
})

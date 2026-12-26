import {
  act,
  cleanup,
  renderHook,
  waitFor,
} from '@testing-library/react'

import {
  afterEach,
  describe,
  expect,
  it,
  vi,
} from 'vitest'

import type {
  LearningSession,
  ReplanResponse,
} from '../../shared/api/types'

import { ApiRequestError } from '../../shared/api/client'

import {
  getLearningSession,
  completeLearningNode,
  replanLearningSession,
  extendLearningSession,
} from './learningApi'

import { useLearningSession } from './useLearningSession'

vi.mock('./learningApi', () => ({
  getLearningSession: vi.fn(),
  completeLearningNode: vi.fn(),
  replanLearningSession: vi.fn(),
  extendLearningSession: vi.fn(),
}))

function makeSession(
  overrides: Partial<LearningSession> = {},
): LearningSession {
  return {
    session_id: 'session-1',
    contract: {
      contract_id: 'contract-1',
      contract_version: 1,
      goal_version: 1,
      topic: 'Git',
      agreed_goal: 'Learn Git fundamentals',
      time_budget_minutes: 30,
      assessment_reserve_minutes: 8,
      required_node_ids: ['repo'],
      challenge_id: 'git-1',
      success_criteria: [],
    },
    graph: {
      contract_id: 'contract-1',
      goal_version: 1,
      graph_version: 1,
      nodes: [{
        node_id: 'repo',
        title: 'Repository Basics',
        description: 'Understand repositories.',
        estimated_minutes: 2,
        prerequisite_ids: [],
        importance: 1,
        mastery_estimate: 0,
        required: true,
        status: 'active',
        evidence_ids: [],
      }],
    },
    challenge: {
      challenge_id: 'git-1',
      type: 'git',
      title: 'Git Practice',
      instructions: 'Complete the challenge.',
      success_criteria: [],
      mcq: null,
    },
    source: 'fixture',
    status: 'active',
    started_at: new Date().toISOString(),
    deadline_at: new Date(
      Date.now() + 30 * 60 * 1000,
    ).toISOString(),
    remaining_seconds: 1800,
    current_node_id: 'repo',
    evidence_ids: [],
    ...overrides,
  }
}

function deferred<T>() {
  let resolve!: (value: T) => void

  const promise = new Promise<T>(done => {
    resolve = done
  })

  return { promise, resolve }
}

async function renderReady(
  session = makeSession(),
) {
  vi.mocked(getLearningSession)
    .mockResolvedValue(session)

  const hook = renderHook(() =>
    useLearningSession(session.session_id),
  )

  await waitFor(() => {
    expect(hook.result.current.status).toBe('ready')
  })

  return hook
}

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('useLearningSession', () => {
  it('loads the requested session', async () => {
    const session = makeSession()
    const { result } = await renderReady(session)

    expect(result.current).toMatchObject({
      status: 'ready',
      session,
      isMutating: false,
      mutationError: null,
    })

    expect(getLearningSession).toHaveBeenCalledWith(
      'session-1',
      expect.any(AbortSignal),
    )
  })

  it('rejects a missing session ID without calling the API', async () => {
    const { result } = renderHook(() =>
      useLearningSession(null),
    )

    await waitFor(() => {
      expect(result.current).toMatchObject({
        status: 'error',
        message: 'A session ID is required.',
      })
    })

    expect(getLearningSession).not.toHaveBeenCalled()
  })

  it('reports session loading errors', async () => {
    vi.mocked(getLearningSession).mockRejectedValue(
      new Error('Session not found.'),
    )

    const { result } = renderHook(() =>
      useLearningSession('missing'),
    )

    await waitFor(() => {
      expect(result.current).toMatchObject({
        status: 'error',
        message: 'Session not found.',
      })
    })
  })

  it('recovers from a loading error through refresh', async () => {
    const session = makeSession()

    vi.mocked(getLearningSession)
      .mockRejectedValueOnce(new Error('Network error.'))
      .mockResolvedValueOnce(session)

    const { result } = renderHook(() =>
      useLearningSession('session-1'),
    )

    await waitFor(() => {
      expect(result.current.status).toBe('error')
    })

    await act(async () => {
      await result.current.refresh()
    })

    expect(result.current).toMatchObject({
      status: 'ready',
      session,
    })
  })

  it('completes a node using authoritative versions', async () => {
    const session = makeSession()

    const updated: LearningSession = {
      ...session,
      graph: {
        ...session.graph,
        graph_version: 2,
        nodes: session.graph.nodes.map(node => ({
          ...node,
          status: 'completed',
        })),
      },
      current_node_id: null,
    }

    const { result } = await renderReady(session)

    vi.mocked(completeLearningNode)
      .mockResolvedValue(updated)

    await act(async () => {
      await result.current.completeNode('repo', {
        mastery_estimate: 0.8,
      })
    })

    expect(completeLearningNode).toHaveBeenCalledWith(
      'session-1',
      'repo',
      {
        goal_version: 1,
        graph_version: 1,
        mastery_estimate: 0.8,
      },
      expect.any(AbortSignal),
    )

    expect(result.current).toMatchObject({
      status: 'ready',
      session: updated,
      isMutating: false,
    })
  })

  it('preserves the complete GPS replan response', async () => {
    const session = makeSession()

    const updated: LearningSession = {
      ...session,
      graph: {
        ...session.graph,
        graph_version: 2,
      },
    }

    const response: ReplanResponse = {
      session: updated,
      outcome: 'replanned',
      reason: 'Optional nodes were skipped.',
      skipped_node_ids: ['remote', 'pr'],
      suggested_extra_minutes: 0,
    }

    const { result } = await renderReady(session)

    vi.mocked(replanLearningSession)
      .mockResolvedValue(response)

    await act(async () => {
      const returned = await result.current.replan({
        trigger: 'time_shortage',
        remaining_minutes: 21,
      })

      expect(returned).toEqual(response)
    })

    expect(replanLearningSession).toHaveBeenCalledWith(
      'session-1',
      {
        goal_version: 1,
        graph_version: 1,
        trigger: 'time_shortage',
        remaining_minutes: 21,
      },
      expect.any(AbortSignal),
    )

    expect(result.current).toMatchObject({
      status: 'ready',
      session: updated,
    })
  })

  it('preserves negotiation information', async () => {
    const session = makeSession()

    const response: ReplanResponse = {
      session,
      outcome: 'needs_negotiation',
      reason: 'Not enough learning time.',
      skipped_node_ids: [],
      suggested_extra_minutes: 6,
    }

    const { result } = await renderReady(session)

    vi.mocked(replanLearningSession)
      .mockResolvedValue(response)

    await act(async () => {
      const returned = await result.current.replan({
        trigger: 'time_shortage',
        remaining_minutes: 15,
      })

      expect(returned).toEqual(response)
    })

    expect(result.current).toMatchObject({
      status: 'ready',
      session,
    })
  })

  it('allows extending an expired session', async () => {
    const expired = makeSession({
      status: 'expired',
      deadline_at: new Date(
        Date.now() - 1000,
      ).toISOString(),
      remaining_seconds: 0,
    })

    const extended: LearningSession = {
      ...expired,
      status: 'active',
      deadline_at: new Date(
        Date.now() + 10 * 60 * 1000,
      ).toISOString(),
      remaining_seconds: 600,
    }

    const { result } = await renderReady(expired)

    vi.mocked(extendLearningSession)
      .mockResolvedValue(extended)

    await act(async () => {
      await result.current.extend({
        extra_minutes: 10,
      })
    })

    expect(extendLearningSession).toHaveBeenCalledWith(
      'session-1',
      {
        goal_version: 1,
        extra_minutes: 10,
      },
      expect.any(AbortSignal),
    )

    expect(result.current).toMatchObject({
      status: 'ready',
      session: extended,
    })
  })

  it('blocks learning mutations after the deadline', async () => {
    const session = makeSession({
      deadline_at: new Date(
        Date.now() - 1000,
      ).toISOString(),
    })

    const { result } = await renderReady(session)

    await act(async () => {
      await result.current.completeNode('repo')

      await result.current.replan({
        trigger: 'manual',
      })
    })

    expect(completeLearningNode).not.toHaveBeenCalled()
    expect(replanLearningSession).not.toHaveBeenCalled()

    expect(result.current.mutationError).toBe(
      'This learning session is no longer active.',
    )
  })

  it('blocks every mutation for a completed session', async () => {
    const session = makeSession({
      status: 'completed',
    })

    const { result } = await renderReady(session)

    await act(async () => {
      await result.current.completeNode('repo')

      await result.current.replan({
        trigger: 'manual',
      })

      await result.current.extend({
        extra_minutes: 10,
      })
    })

    expect(completeLearningNode).not.toHaveBeenCalled()
    expect(replanLearningSession).not.toHaveBeenCalled()
    expect(extendLearningSession).not.toHaveBeenCalled()
  })

  it.each([
    'STALE_GOAL_VERSION',
    'STALE_GRAPH_VERSION',
  ])('refreshes after %s', async (code) => {
    const session = makeSession()

    const updated: LearningSession = {
      ...session,
      graph: {
        ...session.graph,
        graph_version: 2,
      },
    }

    const { result } = await renderReady(session)

    vi.mocked(getLearningSession)
      .mockResolvedValue(updated)

    vi.mocked(completeLearningNode).mockRejectedValue(
      new ApiRequestError(
        'Version changed.',
        code,
        409,
      ),
    )

    await act(async () => {
      await result.current.completeNode('repo')
    })

    expect(getLearningSession).toHaveBeenCalledTimes(2)

    expect(result.current).toMatchObject({
      status: 'ready',
      session: updated,
      isMutating: false,
    })
  })

  it('reports ordinary mutation errors', async () => {
    const session = makeSession()
    const { result } = await renderReady(session)

    vi.mocked(completeLearningNode).mockRejectedValue(
      new Error('Unable to complete node.'),
    )

    await act(async () => {
      await result.current.completeNode('repo')
    })

    expect(result.current).toMatchObject({
      status: 'ready',
      session,
      mutationError: 'Unable to complete node.',
      isMutating: false,
    })
  })

  it('prevents overlapping mutations', async () => {
    const session = makeSession()
    const pending = deferred<LearningSession>()

    const { result } = await renderReady(session)

    vi.mocked(completeLearningNode)
      .mockReturnValue(pending.promise)

    act(() => {
      void result.current.completeNode('repo')
      void result.current.completeNode('repo')

      void result.current.replan({
        trigger: 'manual',
      })
    })

    expect(completeLearningNode).toHaveBeenCalledTimes(1)
    expect(replanLearningSession).not.toHaveBeenCalled()
    expect(result.current.isMutating).toBe(true)

    await act(async () => {
      pending.resolve(session)
      await pending.promise
    })

    expect(result.current.isMutating).toBe(false)
  })

  it('ignores an outdated read after switching sessions', async () => {
    const oldSession = makeSession()
    const newSession = makeSession({
      session_id: 'session-2',
    })

    const pending = deferred<LearningSession>()

    vi.mocked(getLearningSession)
      .mockReturnValueOnce(pending.promise)
      .mockResolvedValueOnce(newSession)

    const { result, rerender } = renderHook(
      ({ sessionId }) => useLearningSession(sessionId),
      {
        initialProps: {
          sessionId: 'session-1',
        },
      },
    )

    await waitFor(() => {
      expect(getLearningSession).toHaveBeenCalledTimes(1)
    })

    const oldSignal =
      vi.mocked(getLearningSession).mock.calls[0][1]

    rerender({
      sessionId: 'session-2',
    })

    await waitFor(() => {
      expect(result.current).toMatchObject({
        status: 'ready',
        session: newSession,
      })
    })

    expect(oldSignal?.aborted).toBe(true)

    await act(async () => {
      pending.resolve(oldSession)
      await pending.promise
    })

    expect(result.current).toMatchObject({
      status: 'ready',
      session: newSession,
    })
  })

  it('ignores an outdated mutation after switching sessions', async () => {
    const oldSession = makeSession()
    const newSession = makeSession({
      session_id: 'session-2',
    })

    const pending = deferred<LearningSession>()

    vi.mocked(getLearningSession)
      .mockResolvedValueOnce(oldSession)
      .mockResolvedValueOnce(newSession)

    vi.mocked(completeLearningNode)
      .mockReturnValue(pending.promise)

    const { result, rerender } = renderHook(
      ({ sessionId }) => useLearningSession(sessionId),
      {
        initialProps: {
          sessionId: 'session-1',
        },
      },
    )

    await waitFor(() => {
      expect(result.current.status).toBe('ready')
    })

    act(() => {
      void result.current.completeNode('repo')
    })

    const oldSignal =
      vi.mocked(completeLearningNode).mock.calls[0][3]

    rerender({
      sessionId: 'session-2',
    })

    await waitFor(() => {
      expect(result.current).toMatchObject({
        status: 'ready',
        session: newSession,
        isMutating: false,
      })
    })

    expect(oldSignal?.aborted).toBe(true)

    await act(async () => {
      pending.resolve(oldSession)
      await pending.promise
    })

    expect(result.current).toMatchObject({
      status: 'ready',
      session: newSession,
      isMutating: false,
    })
  })

  it('does not refresh while a mutation is pending', async () => {
    const session = makeSession()

    const updated: LearningSession = {
        ...session,
        graph: {
        ...session.graph,
        graph_version: 2,
        },
    }

    const pending = deferred<LearningSession>()
    const { result } = await renderReady(session)

    vi.mocked(completeLearningNode)
        .mockReturnValue(pending.promise)

    act(() => {
        void result.current.completeNode('repo')
    })

    expect(result.current.isMutating).toBe(true)

    await act(async () => {
        await result.current.refresh()
    })

    expect(getLearningSession).toHaveBeenCalledTimes(1)
    expect(result.current.isMutating).toBe(true)

    await act(async () => {
        pending.resolve(updated)
        await pending.promise
    })

    expect(result.current).toMatchObject({
        status: 'ready',
        session: updated,
        isMutating: false,
    })
    })

})

import { act, cleanup, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { LessonContent } from '../../shared/api/types'
import { getLearningLesson } from './learningApi'
import { useLearningLesson } from './useLearningLesson'

vi.mock('./learningApi', () => ({ getLearningLesson: vi.fn() }))

function lesson(nodeId = 'node-1'): LessonContent {
  return { node_id: nodeId, title: `Lesson ${nodeId}`, explanation: 'Explanation', examples: [], key_takeaways: [] }
}

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>(done => { resolve = done })
  return { promise, resolve }
}

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('useLearningLesson', () => {
  it('loads and returns a lesson for an eligible node in an active session', async () => {
    vi.mocked(getLearningLesson).mockResolvedValue(lesson())
    const { result } = renderHook(() => useLearningLesson({ sessionId: 'session-1', nodeId: 'node-1', eligible: true, active: true, goalVersion: 1, graphVersion: 2 }))
    expect(result.current.status).toBe('loading')
    await waitFor(() => expect(result.current.status).toBe('success'))
    expect(getLearningLesson).toHaveBeenCalledWith('session-1', 'node-1', expect.any(AbortSignal))
    if (result.current.status === 'success') expect(result.current.lesson.title).toBe('Lesson node-1')
  })

  it.each([
    { nodeId: null, eligible: true, active: true },
    { nodeId: 'node-1', eligible: false, active: true },
    { nodeId: 'node-1', eligible: true, active: false },
  ])('does not fetch when lesson access is unavailable (%o)', ({ nodeId, eligible, active }) => {
    const { result } = renderHook(() => useLearningLesson({ sessionId: 'session-1', nodeId, eligible, active, goalVersion: 1, graphVersion: 2 }))
    expect(result.current.status).toBe('unavailable')
    expect(getLearningLesson).not.toHaveBeenCalled()
  })

  it('protects against stale responses after switching nodes and aborts the old request', async () => {
    const first = deferred<LessonContent>()
    vi.mocked(getLearningLesson).mockReturnValueOnce(first.promise).mockResolvedValueOnce(lesson('node-2'))
    const { result, rerender } = renderHook(({ nodeId }) => useLearningLesson({ sessionId: 'session-1', nodeId, eligible: true, active: true, goalVersion: 1, graphVersion: 2 }), { initialProps: { nodeId: 'node-1' } })
    const oldSignal = vi.mocked(getLearningLesson).mock.calls[0][2]
    rerender({ nodeId: 'node-2' })
    await waitFor(() => expect(result.current.status).toBe('success'))
    await act(async () => { first.resolve(lesson('node-1')) })
    expect(oldSignal?.aborted).toBe(true)
    expect(result.current.status).toBe('success')
    if (result.current.status === 'success') expect(result.current.lesson.node_id).toBe('node-2')
  })

  it('refetches when graph or goal versions change and rejects a mismatched node response', async () => {
    vi.mocked(getLearningLesson).mockResolvedValueOnce(lesson()).mockResolvedValueOnce(lesson('wrong-node'))
    const { result, rerender } = renderHook(({ graphVersion, goalVersion }) => useLearningLesson({ sessionId: 'session-1', nodeId: 'node-1', eligible: true, active: true, goalVersion, graphVersion }), { initialProps: { graphVersion: 2, goalVersion: 1 } })
    await waitFor(() => expect(result.current.status).toBe('success'))
    rerender({ graphVersion: 3, goalVersion: 2 })
    await waitFor(() => expect(result.current.status).toBe('error'))
    expect(getLearningLesson).toHaveBeenCalledTimes(2)
  })

  it.each([
    { sessionId: 'session-2', goalVersion: 1, graphVersion: 2 },
    { sessionId: 'session-1', goalVersion: 2, graphVersion: 2 },
    { sessionId: 'session-1', goalVersion: 1, graphVersion: 3 },
  ])('ignores responses from an outdated session or graph identity (%o)', async identity => {
    const outdated = deferred<LessonContent>()
    vi.mocked(getLearningLesson).mockReturnValueOnce(outdated.promise).mockResolvedValueOnce(lesson())
    const { result, rerender } = renderHook(
      props => useLearningLesson({ ...props, nodeId: 'node-1', eligible: true, active: true }),
      { initialProps: { sessionId: 'session-1', goalVersion: 1, graphVersion: 2 } },
    )
    const outdatedSignal = vi.mocked(getLearningLesson).mock.calls[0][2]
    rerender(identity)
    await waitFor(() => expect(result.current.status).toBe('success'))
    await act(async () => { outdated.resolve(lesson('stale-node')) })
    expect(outdatedSignal?.aborted).toBe(true)
    if (result.current.status === 'success') expect(result.current.lesson.node_id).toBe('node-1')
  })

  it('exposes errors and retries the request', async () => {
    vi.mocked(getLearningLesson).mockRejectedValueOnce(new Error('Service unavailable')).mockResolvedValueOnce(lesson())
    const { result } = renderHook(() => useLearningLesson({ sessionId: 'session-1', nodeId: 'node-1', eligible: true, active: true, goalVersion: 1, graphVersion: 2 }))
    await waitFor(() => expect(result.current.status).toBe('error'))
    act(() => result.current.retry())
    await waitFor(() => expect(result.current.status).toBe('success'))
    expect(getLearningLesson).toHaveBeenCalledTimes(2)
  })
})

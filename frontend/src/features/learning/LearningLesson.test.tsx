import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { KnowledgeNode, LessonContent } from '../../shared/api/types'
import { getLearningLesson } from './learningApi'
import { LearningLesson } from './LearningLesson'

vi.mock('./learningApi', () => ({ getLearningLesson: vi.fn() }))

function makeNode(overrides: Partial<KnowledgeNode> = {}): KnowledgeNode {
  return { node_id: 'node-1', title: 'Node title', description: 'Node summary', estimated_minutes: 6, prerequisite_ids: [], importance: 1, mastery_estimate: 0, required: true, status: 'active', evidence_ids: [], ...overrides }
}

function lesson(nodeId = 'node-1'): LessonContent {
  return { node_id: nodeId, title: 'Real lesson title', explanation: 'A clear explanation.', examples: ['line one\n  line two'], key_takeaways: ['Remember the important idea.'] }
}

function renderLesson({ node = makeNode(), active = true, eligible = true, isMutating = false, onComplete = vi.fn() }: { node?: KnowledgeNode | null; active?: boolean; eligible?: boolean; isMutating?: boolean; onComplete?: (nodeId: string) => void | Promise<void> } = {}) {
  return render(<LearningLesson sessionId="session-1" node={node} eligible={eligible} active={active} goalVersion={1} graphVersion={2} isMutating={isMutating} onComplete={onComplete} />)
}

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('LearningLesson', () => {
  it('renders the generated lesson, examples as text, takeaways, and completion action', async () => {
    vi.mocked(getLearningLesson).mockResolvedValue(lesson())
    const onComplete = vi.fn()
    renderLesson({ onComplete })
    expect(await screen.findByRole('heading', { name: 'Real lesson title' })).toBeTruthy()
    expect(screen.getByText('A clear explanation.')).toBeTruthy()
    expect(screen.getByText((_content, element) => element?.tagName === 'CODE' && element.textContent === 'line one\n  line two')).toBeTruthy()
    expect(screen.getByText('Remember the important idea.')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Mark as complete' }))
    expect(onComplete).toHaveBeenCalledWith('node-1')
    expect(screen.getByText((_content, element) => element?.textContent === 'In progress · 6 min')).toBeTruthy()
  })

  it('shows loading, error, and retry states', async () => {
    let rejectLesson!: (error: Error) => void
    vi.mocked(getLearningLesson).mockReturnValueOnce(new Promise((_, reject) => { rejectLesson = reject })).mockResolvedValueOnce(lesson())
    renderLesson()
    expect(screen.getByRole('status').textContent).toContain('Loading lesson')
    rejectLesson(new Error('Lesson service failed'))
    expect((await screen.findByRole('alert')).textContent).toContain('Lesson service failed')
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByRole('heading', { name: 'Real lesson title' })).toBeTruthy()
  })

  it('disables completion while a mutation is running or lesson is not available', async () => {
    vi.mocked(getLearningLesson).mockResolvedValue(lesson())
    const { rerender } = renderLesson({ isMutating: true })
    const action = await screen.findByRole('button', { name: 'Updating…' }) as HTMLButtonElement
    expect(action.disabled).toBe(true)
    rerender(<LearningLesson sessionId="session-1" node={makeNode()} eligible={true} active={false} goalVersion={1} graphVersion={2} isMutating={false} onComplete={vi.fn()} />)
    expect((screen.getByRole('button', { name: 'Mark as complete' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it.each([
    { status: 'pending' as const, label: 'locked' },
    { status: 'skipped' as const, label: 'skipped' },
  ])('does not request lessons for $label nodes', ({ status }) => {
    renderLesson({ node: makeNode({ status }), eligible: false })
    expect(getLearningLesson).not.toHaveBeenCalled()
    expect(screen.queryByRole('status')).toBeNull()
    expect(screen.getByRole('button', { name: 'Mark as complete' }).getAttribute('disabled')).not.toBeNull()
  })

  it('does not repeat completion for completed nodes while allowing lesson review', async () => {
    vi.mocked(getLearningLesson).mockResolvedValue(lesson())
    renderLesson({ node: makeNode({ status: 'completed' }) })
    expect(await screen.findByRole('heading', { name: 'Real lesson title' })).toBeTruthy()
    expect(screen.getByText('Completed · available to review')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Mark as complete' })).toBeNull()
  })

  it('never renders the previous node lesson while switching nodes', async () => {
    vi.mocked(getLearningLesson).mockResolvedValueOnce(lesson()).mockImplementationOnce(() => new Promise(() => undefined))
    const { rerender } = renderLesson()
    expect(await screen.findByRole('heading', { name: 'Real lesson title' })).toBeTruthy()
    rerender(<LearningLesson sessionId="session-1" node={makeNode({ node_id: 'node-2', title: 'Second node' })} eligible={true} active={true} goalVersion={1} graphVersion={2} isMutating={false} onComplete={vi.fn()} />)
    await waitFor(() => expect(screen.getByRole('status').textContent).toContain('Loading lesson'))
    expect(screen.queryByText('A clear explanation.')).toBeNull()
    expect(screen.getByRole('heading', { name: 'Second node' })).toBeTruthy()
  })
})


import {
  act,
  cleanup,
  render,
  screen,
} from '@testing-library/react'
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from 'vitest'
import {
  MemoryRouter,
  Route,
  Routes,
} from 'react-router-dom'
import type {
  LearningSession,
  ProofOfLearning,
} from '../../shared/api/types'
import { LearningAssessment } from './LearningAssessment'
import { LearningWorkspace } from './LearningWorkspace'

const mocks = vi.hoisted(() => ({
  git: vi.fn(),
  mcq: vi.fn(),
  refresh: vi.fn(),
  useLearningSession: vi.fn(),
}))

vi.mock('../evidence/GitSandbox', () => ({
  GitSandbox: mocks.git,
}))

vi.mock('../evidence/McqChallenge', () => ({
  McqChallenge: mocks.mcq,
}))

vi.mock('./useLearningSession', () => ({
  useLearningSession: mocks.useLearningSession,
}))

vi.mock('./KnowledgeGraph', () => ({
  KnowledgeGraph: () => <div>Knowledge graph</div>,
}))

vi.mock('./LearningGPS', () => ({
  LearningGPS: () => <div>Learning GPS</div>,
}))

vi.mock('./SessionTimer', () => ({
  SessionTimer: () => <div>Session timer</div>,
}))

vi.mock('./LearningLesson', () => ({
  LearningLesson: () => <div>Learning lesson</div>,
}))

function makeSession(
  type: LearningSession['challenge']['type'] = 'mcq',
): LearningSession {
  const criteria = [
    {
      criterion_id: 'criterion-1',
      description: 'Choose the correct answer',
      required: true,
    },
  ]

  return {
    session_id: 'session-1',
    contract: {
      contract_id: 'contract-1',
      contract_version: 1,
      goal_version: 2,
      topic: 'Python',
      agreed_goal: 'Learn Python dictionaries',
      time_budget_minutes: 30,
      assessment_reserve_minutes: 5,
      required_node_ids: ['node-1'],
      challenge_id: 'challenge-1',
      success_criteria: criteria,
    },
    graph: {
      contract_id: 'contract-1',
      goal_version: 2,
      graph_version: 1,
      nodes: [
        {
          node_id: 'node-1',
          title: 'Dictionaries',
          description: 'Learn key-value pairs',
          estimated_minutes: 5,
          prerequisite_ids: [],
          importance: 1,
          mastery_estimate: 0,
          required: true,
          status: 'active',
          evidence_ids: [],
        },
      ],
    },
    challenge: {
      challenge_id: 'challenge-1',
      type,
      title: 'Practice',
      instructions: 'Complete the assessment',
      success_criteria: criteria,
      mcq:
        type === 'mcq'
          ? {
              question: 'What does a dictionary store?',
              options: [
                {
                  option_id: 'a',
                  text: 'Key-value pairs',
                },
                {
                  option_id: 'b',
                  text: 'Only numbers',
                },
              ],
            }
          : null,
    },
    source: 'fixture',
    status: 'active',
    started_at: new Date().toISOString(),
    deadline_at: new Date(
      Date.now() + 30 * 60_000,
    ).toISOString(),
    remaining_seconds: 1800,
    current_node_id: 'node-1',
    evidence_ids: [],
  }
}

function makeProof(
  overrides: Partial<ProofOfLearning> = {},
): ProofOfLearning {
  return {
    record_id: 'record-1',
    session_id: 'session-1',
    challenge_id: 'challenge-1',
    goal_version: 2,
    agreed_goal: 'Learn Python dictionaries',
    status: 'passed',
    evidence: [],
    created_at: new Date().toISOString(),
    ...overrides,
  }
}

function renderWorkspace(session = makeSession()) {
  mocks.useLearningSession.mockReturnValue({
    status: 'ready',
    session,
    refresh: mocks.refresh,
    completeNode: vi.fn(),
    replan: vi.fn(),
    extend: vi.fn(),
    isMutating: false,
    mutationError: null,
  })

  return render(
    <MemoryRouter
      initialEntries={['/learn?session_id=session-1']}
    >
      <Routes>
        <Route
          path="/learn"
          element={<LearningWorkspace />}
        />
        <Route
          path="/record"
          element={<div>Proof record page</div>}
        />
      </Routes>
    </MemoryRouter>,
  )
}

async function submitProof(proof: ProofOfLearning) {
  const calls = mocks.mcq.mock.calls
  const props = calls[calls.length - 1][0]

  await act(async () => {
    await props.onAssessed(proof)
  })
}

beforeEach(() => {
  vi.resetAllMocks()

  mocks.git.mockImplementation(() => (
    <div>Git playground mock</div>
  ))

  mocks.mcq.mockImplementation(() => (
    <div>MCQ challenge mock</div>
  ))
})

afterEach(cleanup)

describe('LearningAssessment', () => {
  it('renders Git with the correct session context', () => {
    const onAssessed = vi.fn()

    render(
      <LearningAssessment
        session={makeSession('git')}
        expired={false}
        onAssessed={onAssessed}
      />,
    )

    expect(
      screen.getByText('Git playground mock'),
    ).toBeTruthy()

    expect(mocks.git.mock.calls[0][0]).toEqual(
      expect.objectContaining({
        sessionId: 'session-1',
        challengeId: 'challenge-1',
        goalVersion: 2,
        onAssessed,
      }),
    )

    expect(mocks.mcq).not.toHaveBeenCalled()
  })

  it('renders MCQ with public question and criteria', () => {
    const session = makeSession()
    const onAssessed = vi.fn()

    render(
      <LearningAssessment
        session={session}
        expired={false}
        onAssessed={onAssessed}
      />,
    )

    expect(
      screen.getByText('MCQ challenge mock'),
    ).toBeTruthy()

    expect(mocks.mcq.mock.calls[0][0]).toEqual(
      expect.objectContaining({
        sessionId: session.session_id,
        challengeId: session.challenge.challenge_id,
        goalVersion: session.contract.goal_version,
        question: session.challenge.mcq?.question,
        options: session.challenge.mcq?.options,
        criteria: session.challenge.success_criteria,
        onAssessed,
      }),
    )

    expect(mocks.git).not.toHaveBeenCalled()
  })

  it('blocks assessment when time has expired', () => {
    render(
      <LearningAssessment
        session={makeSession()}
        expired={true}
      />,
    )

    expect(
      screen.getByText('Practice paused'),
    ).toBeTruthy()

    expect(mocks.mcq).not.toHaveBeenCalled()
    expect(mocks.git).not.toHaveBeenCalled()
  })

  it('blocks assessment for completed sessions', () => {
    render(
      <LearningAssessment
        session={{
          ...makeSession(),
          status: 'completed',
        }}
        expired={false}
      />,
    )

    expect(
      screen.getByText('Assessment complete'),
    ).toBeTruthy()

    expect(mocks.mcq).not.toHaveBeenCalled()
    expect(mocks.git).not.toHaveBeenCalled()
  })

  it('handles unsupported challenge types', () => {
    render(
      <LearningAssessment
        session={makeSession('teach_back')}
        expired={false}
      />,
    )

    expect(screen.getByRole('alert').textContent)
      .toContain('currently unavailable')

    expect(mocks.mcq).not.toHaveBeenCalled()
    expect(mocks.git).not.toHaveBeenCalled()
  })

  it('handles missing MCQ content', () => {
    const session = makeSession()
    session.challenge.mcq = null

    render(
      <LearningAssessment
        session={session}
        expired={false}
      />,
    )

    expect(screen.getByRole('alert').textContent)
      .toContain('currently unavailable')

    expect(mocks.mcq).not.toHaveBeenCalled()
  })
})

describe('LearningWorkspace assessment flow', () => {
  it('navigates after a verified successful assessment', async () => {
    const session = makeSession()

    mocks.refresh.mockResolvedValue({
      ...session,
      status: 'completed',
    })

    renderWorkspace(session)

    await submitProof(makeProof())

    expect(mocks.refresh).toHaveBeenCalledTimes(1)

    expect(
      screen.getByText('Proof record page'),
    ).toBeTruthy()
  })

  it.each(['not_yet', 'partial'] as const)(
    'does not finish the session for %s proof',
    async status => {
      renderWorkspace()

      await submitProof(makeProof({ status }))

      expect(mocks.refresh).not.toHaveBeenCalled()

      expect(
        screen.queryByText('Proof record page'),
      ).toBeNull()

      expect(
        screen.getByText('MCQ challenge mock'),
      ).toBeTruthy()
    },
  )

  it.each([
    { session_id: 'other-session' },
    { challenge_id: 'other-challenge' },
    { goal_version: 999 },
  ])(
    'ignores mismatched proof context: %j',
    async overrides => {
      renderWorkspace()

      await submitProof(makeProof(overrides))

      expect(mocks.refresh).not.toHaveBeenCalled()

      expect(
        screen.queryByText('Proof record page'),
      ).toBeNull()
    },
  )

  it('does not navigate when refresh returns no session', async () => {
    mocks.refresh.mockResolvedValue(undefined)

    renderWorkspace()

    await submitProof(makeProof())

    expect(mocks.refresh).toHaveBeenCalledTimes(1)

    expect(
      screen.queryByText('Proof record page'),
    ).toBeNull()
  })

  it('does not navigate when backend session remains active', async () => {
    const session = makeSession()

    mocks.refresh.mockResolvedValue(session)

    renderWorkspace(session)

    await submitProof(makeProof())

    expect(mocks.refresh).toHaveBeenCalledTimes(1)

    expect(
      screen.queryByText('Proof record page'),
    ).toBeNull()
  })

  it.each([
    { session_id: 'other-session' },
    {
      contract: {
        ...makeSession().contract,
        goal_version: 999,
      },
    },
    {
      challenge: {
        ...makeSession().challenge,
        challenge_id: 'other-challenge',
      },
    },
  ])(
    'does not navigate when refreshed context changes: %j',
    async overrides => {
      const session = makeSession()

      mocks.refresh.mockResolvedValue({
        ...session,
        status: 'completed',
        ...overrides,
      })

      renderWorkspace(session)

      await submitProof(makeProof())

      expect(mocks.refresh).toHaveBeenCalledTimes(1)

      expect(
        screen.queryByText('Proof record page'),
      ).toBeNull()
    },
  )

  it('blocks assessment after the local deadline', () => {
    renderWorkspace({
      ...makeSession(),
      deadline_at: new Date(
        Date.now() - 1000,
      ).toISOString(),
    })

    expect(
      screen.getByText('Practice paused'),
    ).toBeTruthy()

    expect(mocks.mcq).not.toHaveBeenCalled()
  })
})

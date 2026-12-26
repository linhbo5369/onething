import { describe, expect, it } from 'vitest'
import type {
  KnowledgeNode,
  LearningSession,
} from '../../shared/api/types'
import {
  isNodeEligible,
  getEligibleNodes,
  getRequiredNodeProgress,
  getSelectedNode,
  getRemainingTimeSeconds,
} from './learningSelectors'

function makeNode(
  nodeId: string,
  overrides: Partial<KnowledgeNode> = {},
): KnowledgeNode {
  return {
    node_id: nodeId,
    title: nodeId,
    description: `Learn ${nodeId}`,
    estimated_minutes: 3,
    prerequisite_ids: [],
    importance: 1,
    mastery_estimate: 0,
    required: true,
    status: 'pending',
    evidence_ids: [],
    ...overrides,
  }
}

function makeSession(
  nodes: KnowledgeNode[],
  currentNodeId: string | null = null,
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
      required_node_ids: ['repo', 'branch'],
      challenge_id: 'git-1',
      success_criteria: [],
    },
    graph: {
      contract_id: 'contract-1',
      goal_version: 1,
      graph_version: 1,
      nodes,
    },
    challenge: {
      challenge_id: 'git-1',
      type: 'git',
      title: 'Git Practice',
      instructions: 'Complete the Git challenge.',
      success_criteria: [],
      mcq: null,
    },
    source: 'fixture',
    status: 'active',
    started_at: '2026-12-26T10:00:00Z',
    deadline_at: '2026-12-26T10:30:00Z',
    remaining_seconds: 1800,
    current_node_id: currentNodeId,
    evidence_ids: [],
  }
}

describe('isNodeEligible', () => {
  it('allows a node without prerequisites', () => {
    const node = makeNode('repo')

    expect(isNodeEligible(node, [node])).toBe(true)
  })

  it('blocks a node with unfinished prerequisites', () => {
    const repo = makeNode('repo')

    const branch = makeNode('branch', {
      prerequisite_ids: ['repo'],
    })

    expect(
      isNodeEligible(branch, [repo, branch]),
    ).toBe(false)
  })

  it('allows a node after its prerequisites are completed', () => {
    const repo = makeNode('repo', {
      status: 'completed',
    })

    const branch = makeNode('branch', {
      prerequisite_ids: ['repo'],
    })

    expect(
      isNodeEligible(branch, [repo, branch]),
    ).toBe(true)
  })

  it('requires every prerequisite to be completed', () => {
    const repo = makeNode('repo', {
      status: 'completed',
    })

    const branch = makeNode('branch')

    const commit = makeNode('commit', {
      prerequisite_ids: ['repo', 'branch'],
    })

    expect(
      isNodeEligible(commit, [repo, branch, commit]),
    ).toBe(false)
  })

  it('blocks a node with a missing prerequisite', () => {
    const node = makeNode('branch', {
      prerequisite_ids: ['missing'],
    })

    expect(isNodeEligible(node, [node])).toBe(false)
  })

  it('allows reviewing completed nodes', () => {
    const node = makeNode('repo', {
      status: 'completed',
    })

    expect(isNodeEligible(node, [node])).toBe(true)
  })

  it('blocks skipped nodes', () => {
    const node = makeNode('remote', {
      status: 'skipped',
    })

    expect(isNodeEligible(node, [node])).toBe(false)
  })
})

describe('getEligibleNodes', () => {
  it('returns completed and unlocked nodes only', () => {
    const nodes = [
      makeNode('repo', {
        status: 'completed',
      }),
      makeNode('branch', {
        prerequisite_ids: ['repo'],
      }),
      makeNode('commit', {
        prerequisite_ids: ['branch'],
      }),
      makeNode('remote', {
        status: 'skipped',
        required: false,
      }),
    ]

    const session = makeSession(nodes)

    expect(
      getEligibleNodes(session).map(node => node.node_id),
    ).toEqual(['repo', 'branch'])
  })
})

describe('getRequiredNodeProgress', () => {
  it('counts required nodes only', () => {
    const session = makeSession([
      makeNode('repo', {
        status: 'completed',
      }),
      makeNode('branch'),
      makeNode('remote', {
        status: 'completed',
        required: false,
      }),
    ])

    expect(getRequiredNodeProgress(session)).toEqual({
      completed: 1,
      total: 2,
      remaining: 1,
    })
  })

  it('reports all required nodes completed', () => {
    const session = makeSession([
      makeNode('repo', {
        status: 'completed',
      }),
      makeNode('branch', {
        status: 'completed',
      }),
    ])

    expect(getRequiredNodeProgress(session)).toEqual({
      completed: 2,
      total: 2,
      remaining: 0,
    })
  })

  it('handles an empty graph', () => {
    expect(
      getRequiredNodeProgress(makeSession([])),
    ).toEqual({
      completed: 0,
      total: 0,
      remaining: 0,
    })
  })
})

describe('getSelectedNode', () => {
  it('prefers the eligible current node', () => {
    const session = makeSession([
      makeNode('repo', {
        status: 'completed',
      }),
      makeNode('branch', {
        status: 'active',
        prerequisite_ids: ['repo'],
      }),
    ], 'branch')

    expect(
      getSelectedNode(session)?.node_id,
    ).toBe('branch')
  })

  it('ignores a skipped current node', () => {
    const session = makeSession([
      makeNode('remote', {
        status: 'skipped',
      }),
      makeNode('repo', {
        status: 'active',
      }),
    ], 'remote')

    expect(
      getSelectedNode(session)?.node_id,
    ).toBe('repo')
  })

  it('falls back to an eligible pending node', () => {
    const session = makeSession([
      makeNode('branch', {
        prerequisite_ids: ['repo'],
      }),
      makeNode('repo'),
    ])

    expect(
      getSelectedNode(session)?.node_id,
    ).toBe('repo')
  })

  it('falls back to a completed node for review', () => {
    const session = makeSession([
      makeNode('repo', {
        status: 'completed',
      }),
      makeNode('remote', {
        status: 'skipped',
      }),
    ])

    expect(
      getSelectedNode(session)?.node_id,
    ).toBe('repo')
  })

  it('returns null when no eligible node exists', () => {
    const session = makeSession([
      makeNode('branch', {
        prerequisite_ids: ['missing'],
      }),
      makeNode('remote', {
        status: 'skipped',
      }),
    ])

    expect(getSelectedNode(session)).toBeNull()
  })

  it('returns null for an empty graph', () => {
    expect(
      getSelectedNode(makeSession([])),
    ).toBeNull()
  })
})

describe('getRemainingTimeSeconds', () => {
  const session = {
    deadline_at: '2026-12-26T10:30:00Z',
  }

  it('calculates remaining time from the deadline', () => {
    const now = Date.parse('2026-12-26T10:20:00Z')

    expect(
      getRemainingTimeSeconds(session, now),
    ).toBe(600)
  })

  it('accepts a Date object', () => {
    const now = new Date('2026-12-26T10:29:00Z')

    expect(
      getRemainingTimeSeconds(session, now),
    ).toBe(60)
  })

  it('rounds up partial seconds', () => {
    const now = Date.parse('2026-12-26T10:29:59.500Z')

    expect(
      getRemainingTimeSeconds(session, now),
    ).toBe(1)
  })

  it('returns zero at the deadline', () => {
    const now = Date.parse(session.deadline_at)

    expect(
      getRemainingTimeSeconds(session, now),
    ).toBe(0)
  })

  it('never returns negative remaining time', () => {
    const now = Date.parse('2026-12-26T10:31:00Z')

    expect(
      getRemainingTimeSeconds(session, now),
    ).toBe(0)
  })

  it('handles an invalid deadline', () => {
    expect(
      getRemainingTimeSeconds({
        deadline_at: 'invalid',
      }),
    ).toBe(0)
  })

  it('handles an invalid current time', () => {
    expect(
      getRemainingTimeSeconds(session, Number.NaN),
    ).toBe(0)
  })
})

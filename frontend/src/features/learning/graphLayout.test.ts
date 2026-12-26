import { describe, expect, it } from 'vitest'
import type { KnowledgeNode } from '../../shared/api/types'
import { layoutKnowledgeGraph, NODE_WIDTH, NODE_HEIGHT, COLUMN_GAP } from './graphLayout'

function node(nodeId: string, prerequisite_ids: string[] = []): KnowledgeNode {
  return {
    node_id: nodeId,
    title: nodeId,
    description: `Learn ${nodeId}`,
    estimated_minutes: 3,
    prerequisite_ids,
    importance: 1,
    mastery_estimate: 0,
    required: true,
    status: 'pending',
    evidence_ids: [],
  }
}

describe('layoutKnowledgeGraph', () => {
  it('places prerequisite nodes in earlier columns and reports containing dimensions', () => {
    const layout = layoutKnowledgeGraph([
      node('foundation'),
      node('practice', ['foundation']),
      node('review', ['practice']),
    ])

    expect(layout.nodes.map(item => [item.node.node_id, item.column, item.x])).toEqual([
      ['foundation', 0, 0],
      ['practice', 1, NODE_WIDTH + COLUMN_GAP],
      ['review', 2, 2 * (NODE_WIDTH + COLUMN_GAP)],
    ])
    expect(layout.edges).toEqual([{ from: 0, to: 1 }, { from: 1, to: 2 }])
    expect(layout.width).toBe(3 * NODE_WIDTH + 2 * COLUMN_GAP)
    expect(layout.height).toBe(NODE_HEIGHT)
    expect(layout.nodes.every(item => item.x + NODE_WIDTH <= layout.width && item.y + NODE_HEIGHT <= layout.height)).toBe(true)
  })

  it('returns an empty bounded layout for no nodes', () => {
    expect(layoutKnowledgeGraph([])).toEqual({ nodes: [], edges: [], width: 0, height: 0 })
  })
})

import type { KnowledgeNode } from '../../shared/api/types'

export interface GraphLayoutNode {
  index: number
  node: KnowledgeNode
  column: number
  row: number
  x: number
  y: number
}

export interface GraphLayoutEdge {
  from: number
  to: number
}

export interface KnowledgeGraphLayout {
  nodes: GraphLayoutNode[]
  edges: GraphLayoutEdge[]
  width: number
  height: number
}

export const NODE_WIDTH = 112
export const NODE_HEIGHT = 48
export const COLUMN_GAP = 18
export const ROW_GAP = 8

function compareNodeIds(left: GraphLayoutNode, right: GraphLayoutNode): number {
  return left.node.node_id.localeCompare(right.node.node_id) || left.index - right.index
}

export function layoutKnowledgeGraph(nodes: readonly KnowledgeNode[]): KnowledgeGraphLayout {
  if (!Array.isArray(nodes) || nodes.length === 0) {
    return { nodes: [], edges: [], width: 0, height: 0 }
  }

  const validNodes = nodes
    .map((node, index) => ({ node, index }))
    .filter(({ node }) =>
      node !== null &&
      typeof node === 'object' &&
      typeof node.node_id === 'string' &&
      Array.isArray(node.prerequisite_ids),
    )
    .map(({ node, index }) => ({
      index,
      node,
      column: 0,
      row: 0,
      x: 0,
      y: 0,
    }))

  if (validNodes.length === 0) {
    return { nodes: [], edges: [], width: 0, height: 0 }
  }

  const firstIndexById = new Map<string, number>()
  for (const item of validNodes) {
    if (!firstIndexById.has(item.node.node_id)) {
      firstIndexById.set(item.node.node_id, item.index)
    }
  }

  const incoming = new Map<number, Set<number>>()
  const outgoing = new Map<number, Set<number>>()
  for (const item of validNodes) {
    incoming.set(item.index, new Set())
    outgoing.set(item.index, new Set())
  }

  for (const item of validNodes) {
    const prerequisites = new Set(item.node.prerequisite_ids)
    for (const prerequisiteId of prerequisites) {
      if (typeof prerequisiteId !== 'string') {
        continue
      }
      const prerequisiteIndex = firstIndexById.get(prerequisiteId)
      if (prerequisiteIndex === undefined || prerequisiteIndex === item.index) continue
      incoming.get(item.index)?.add(prerequisiteIndex)
      outgoing.get(prerequisiteIndex)?.add(item.index)
    }
  }

  const nodeByIndex = new Map(validNodes.map(item => [item.index, item]))
  const remainingIncoming = new Map(
    [...incoming].map(([index, dependencies]) => [index, dependencies.size]),
  )
  const available = validNodes
    .filter(item => remainingIncoming.get(item.index) === 0)
    .sort(compareNodeIds)
  const columnByIndex = new Map<number, number>()
  const processed = new Set<number>()

  while (available.length > 0) {
    const current = available.shift()
    if (!current) break
    processed.add(current.index)

    const currentColumn = columnByIndex.get(current.index) ?? 0
    for (const dependentIndex of [...(outgoing.get(current.index) ?? [])]
      .sort((left, right) => compareNodeIds(nodeByIndex.get(left)!, nodeByIndex.get(right)!))) {
      columnByIndex.set(
        dependentIndex,
        Math.max(columnByIndex.get(dependentIndex) ?? 0, currentColumn + 1),
      )
      const nextIncoming = (remainingIncoming.get(dependentIndex) ?? 0) - 1
      remainingIncoming.set(dependentIndex, nextIncoming)
      if (nextIncoming === 0) {
        const dependent = nodeByIndex.get(dependentIndex)
        if (dependent) {
          available.push(dependent)
          available.sort(compareNodeIds)
        }
      }
    }
  }

  const unresolved = validNodes.filter(item => !processed.has(item.index)).sort(compareNodeIds)
  const fallbackColumn = Math.max(0, ...columnByIndex.values()) + (unresolved.length > 0 ? 1 : 0)
  for (const item of unresolved) columnByIndex.set(item.index, fallbackColumn)

  const layers = new Map<number, GraphLayoutNode[]>()
  for (const item of validNodes) {
    item.column = columnByIndex.get(item.index) ?? 0
    const layer = layers.get(item.column) ?? []
    layer.push(item)
    layers.set(item.column, layer)
  }

  let maxRows = 0
  for (const layer of layers.values()) {
    layer.sort(compareNodeIds)
    maxRows = Math.max(maxRows, layer.length)
    layer.forEach((item, row) => {
      item.row = row
      item.x = item.column * (NODE_WIDTH + COLUMN_GAP)
      item.y = row * (NODE_HEIGHT + ROW_GAP)
    })
  }

  const edges: GraphLayoutEdge[] = []
  for (const item of validNodes) {
    for (const prerequisiteIndex of incoming.get(item.index) ?? []) {
      const prerequisite = nodeByIndex.get(prerequisiteIndex)
      if (prerequisite && prerequisite.column < item.column) {
        edges.push({ from: prerequisiteIndex, to: item.index })
      }
    }
  }
  edges.sort((left, right) => left.from - right.from || left.to - right.to)

  const maxColumn = Math.max(...validNodes.map(item => item.column))
  return {
    nodes: validNodes,
    edges,
    width: (maxColumn + 1) * NODE_WIDTH + maxColumn * COLUMN_GAP,
    height: maxRows * NODE_HEIGHT + Math.max(0, maxRows - 1) * ROW_GAP,
  }
}

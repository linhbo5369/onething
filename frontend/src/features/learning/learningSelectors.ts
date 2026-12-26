import type { KnowledgeNode, LearningSession } from '../../shared/api/types'

export function isNodeEligible(
  node: KnowledgeNode,
  nodes: readonly KnowledgeNode[],
): boolean {
  if (node.status === 'completed') return true
  if (node.status === 'skipped') return false

  const completedNodeIds = new Set(
    nodes
      .filter(candidate => candidate.status === 'completed')
      .map(candidate => candidate.node_id),
  )

  return node.prerequisite_ids.every(id => completedNodeIds.has(id))
}

export function getEligibleNodes(session: LearningSession): KnowledgeNode[] {
  return session.graph.nodes.filter(node =>
    isNodeEligible(node, session.graph.nodes),
  )
}

export function getRequiredNodeProgress(session: LearningSession) {
  const requiredNodes = session.graph.nodes.filter(node =>
    session.contract.required_node_ids.includes(node.node_id),
  )
  const completed = requiredNodes.filter(node => node.status === 'completed').length

  return {
    completed,
    total: requiredNodes.length,
    remaining: requiredNodes.length - completed,
  }
}

export function getSelectedNode(session: LearningSession): KnowledgeNode | null {
  const nodes = session.graph.nodes
  const currentNode = nodes.find(node => node.node_id === session.current_node_id)
  if (currentNode && isNodeEligible(currentNode, nodes)) return currentNode

  const activeNode = nodes.find(node => node.status === 'active')
  if (activeNode && isNodeEligible(activeNode, nodes)) return activeNode

  return nodes.find(node => node.status === 'pending' && isNodeEligible(node, nodes)) ??
    nodes.find(node => node.status === 'completed') ??
    null
}

export function getRemainingTimeSeconds(
  session: Pick<LearningSession, 'deadline_at'>,
  now: number | Date = Date.now(),
): number {
  const deadline = Date.parse(session.deadline_at)
  const currentTime = now instanceof Date ? now.getTime() : now

  if (!Number.isFinite(deadline) || !Number.isFinite(currentTime)) return 0
  return Math.max(0, Math.ceil((deadline - currentTime) / 1000))
}

import type { KnowledgeNode } from '../../shared/api/types'
import { isNodeEligible } from './learningSelectors'
import {
  layoutKnowledgeGraph,
  NODE_WIDTH,
  NODE_HEIGHT,
} from './graphLayout'
import { LockKeyhole } from 'lucide-react'

interface KnowledgeGraphProps {
  nodes: readonly KnowledgeNode[]
  selectedNodeId: string | null
  onSelectNode: (node: KnowledgeNode) => void
}

const STATUS_LABELS: Record<KnowledgeNode['status'], string> = {
  completed: 'Completed',
  active: 'Active',
  pending: 'Available',
  skipped: 'Deferred',
}

export function KnowledgeGraph({ nodes, selectedNodeId, onSelectNode }: KnowledgeGraphProps) {
  const layout = layoutKnowledgeGraph(nodes)
  const nodeByIndex = new Map(layout.nodes.map(item => [item.index, item]))
  const deferred = nodes.filter(node => node.status === 'skipped')
  const visibleNodes = layout.nodes.filter(item => item.node.status !== 'skipped')
  const visibleIndices = new Set(visibleNodes.map(item => item.index))
  const visibleEdges = layout.edges.filter(edge => visibleIndices.has(edge.from) && visibleIndices.has(edge.to))
  const layoutWidth = Math.max(
    NODE_WIDTH,
    ...visibleNodes.map(item => item.x + NODE_WIDTH),
  )

  const layoutHeight = Math.max(
    NODE_HEIGHT,
    ...visibleNodes.map(item => item.y + NODE_HEIGHT),
  )

  if (nodes.length === 0 || layout.nodes.length === 0) {
    return (
      <section className="flex h-full min-w-0 flex-col rounded-gadget bg-surface-container-lowest p-5 lg:p-6" aria-labelledby="knowledge-graph-title">
        <h2 id="knowledge-graph-title" className="font-display text-xl font-bold text-on-surface">Your knowledge graph</h2>
        <p className="mt-3 text-sm text-on-surface-variant">No valid learning nodes are available in this session yet.</p>
      </section>
    )
  }

  return (
    <section className="flex h-full min-w-0 flex-col rounded-gadget bg-surface-container-lowest p-5 lg:p-6" aria-labelledby="knowledge-graph-title">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2
          id="knowledge-graph-title"
          className="font-display text-sm font-semibold text-on-surface"
        >
          Dynamic Knowledge Graph
        </h2>

        <span className="font-mono text-xs text-secondary">
          {nodes.filter(node => node.required && node.status === 'completed').length}
          {' / '}
          {nodes.filter(node => node.required).length}
          {' required complete'}
        </span>
      </div>

      <div
        className="mt-4 min-w-0 overflow-x-auto px-1 py-2 focus-visible:outline-2 focus-visible:outline-secondary"
        tabIndex={0}
        aria-label="Scrollable learning graph"
      >
        <div className="relative" style={{ width: layoutWidth, height: layoutHeight }}>
          <svg
            className="pointer-events-none absolute left-0 top-0 overflow-visible"
            width={layoutWidth}
            height={layoutHeight}
            aria-hidden="true"
          >
            <defs>
              <marker
                id="knowledge-graph-arrow"
                markerWidth="6"
                markerHeight="6"
                refX="5"
                refY="3"
                orient="auto"
                markerUnits="userSpaceOnUse"
              >
                <path
                  d="M1 1 L5 3 L1 5"
                  fill="none"
                  stroke="var(--outline)"
                  strokeWidth="1.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </marker>
            </defs>
            {visibleEdges.map(edge => {
              const from = nodeByIndex.get(edge.from)
              const to = nodeByIndex.get(edge.to)
              if (!from || !to) return null
              const startX = from.x + NODE_WIDTH + 4
              const startY = from.y + NODE_HEIGHT / 2
              const endX = to.x - 5
              const endY = to.y + NODE_HEIGHT / 2
              const middleX = (startX + endX) / 2
              return (
                <path
                  key={`${from.node.node_id}-${to.node.node_id}`}
                  d={`M ${startX} ${startY} C ${middleX} ${startY}, ${middleX} ${endY}, ${endX} ${endY}`}
                  fill="none"
                  stroke="var(--outline)"
                  strokeWidth="1.1"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  markerEnd="url(#knowledge-graph-arrow)"
                />
              )
            })}
          </svg>

          {visibleNodes.map(item => {
            const node = item.node
            const eligible = isNodeEligible(node, nodes)
            const selectable = eligible && (node.status === 'completed' || node.status === 'active' || node.status === 'pending')
            const selected = selectedNodeId === node.node_id
            const className = `absolute flex items-center justify-center rounded-full px-2 text-center text-xs font-medium leading-tight transition-colors duration-150 ${
              selected
                ? 'bg-primary text-on-primary'
                : node.status === 'completed'
                  ? 'bg-secondary-container text-on-secondary-container'
                  : node.status === 'active'
                    ? 'bg-pastel-aqua text-on-pastel-aqua'
                    : eligible
                      ? 'bg-surface-container text-on-surface'
                      : 'bg-surface-container-low text-on-surface-variant'
            } ${
              selectable
                ? 'cursor-pointer hover:brightness-95'
                : 'cursor-default'
            } focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary`
            const content = (
              <span
                className="line-clamp-3 min-w-0 break-words"
                title={`${node.title} — ${eligible ? STATUS_LABELS[node.status] : 'Locked'}`}
              >
                {node.status === 'pending' && !eligible && (
                  <LockKeyhole
                    className="mr-1 inline-block size-3 align-[-2px]"
                    aria-hidden="true"
                  />
                )}
                {node.title}
              </span>
            )

            return selectable ? (
              <button
                key={`${node.node_id}-${item.index}`}
                className={className}
                style={{
                  left: item.x,
                  top: item.y,
                  width: NODE_WIDTH,
                  height: NODE_HEIGHT,
                }}
                type="button"
                aria-pressed={selected}
                aria-label={`${node.title}, ${node.status === 'pending' && !eligible ? 'locked' : STATUS_LABELS[node.status]}`}
                onClick={() => onSelectNode(node)}
              >
                {content}
              </button>
            ) : (
              <div
                key={`${node.node_id}-${item.index}`}
                className={className}
                style={{
                  left: item.x,
                  top: item.y,
                  width: NODE_WIDTH,
                  height: NODE_HEIGHT,
                }}
                aria-label={`${node.title}, ${node.status === 'pending' && !eligible ? 'locked' : STATUS_LABELS[node.status]}`}
              >
                {content}
              </div>
            )
          })}
        </div>
      </div>

      {deferred.length > 0 && (
        <div className="mt-4" aria-labelledby="deferred-nodes-title">
          <h3 id="deferred-nodes-title" className="text-sm font-semibold text-on-surface">Deferred</h3>
          <ul className="mt-2 flex flex-wrap gap-2">
            {deferred.map(node => (
              <li key={node.node_id} className="max-w-full break-words rounded-full bg-surface-container px-3 py-1.5 text-xs text-on-surface-variant" title={node.title}>
                {node.title}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}

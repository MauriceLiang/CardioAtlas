import type { SimulationLinkDatum, SimulationNodeDatum } from 'd3-force'
import type { GraphEdge, GraphNode } from '../../api/graph'

export interface GraphResult {
  key: string
  nodes: readonly GraphNode[]
  edges: readonly GraphEdge[]
  centerId: string | null
  mode: 'neighborhood' | 'path' | 'overview'
  graphVersion?: string
}

export interface SimNode extends SimulationNodeDatum {
  id: string
  label: string
  kind: GraphNode['kind']
  degree: number
  radius: number
}

export interface SimLink extends SimulationLinkDatum<SimNode> {
  id: string
  source: string | SimNode
  target: string | SimNode
  leaf?: boolean
}

export interface SimulationData {
  nodes: SimNode[]
  links: SimLink[]
  errors: string[]
}

export const GRAPH_PHYSICS = Object.freeze({
  chargeStrength: -280,
  chargeDistanceMin: 12,
  chargeDistanceMax: 720,
  linkDistance: 110,
  linkStrength: 0.25,
  leafLinkDistance: 82,
  leafLinkStrength: 0.55,
  linkIterations: 1,
  centerStrength: 0.045,
  collisionPadding: 8,
  collisionStrength: 0.9,
  collisionIterations: 2,
  velocityDecay: 0.4,
  alphaMin: 0.002,
  alphaDecay: 0.035,
  initialAlpha: 1,
  warmTicks: 80,
  dragAlpha: 0.45,
  dragAlphaTarget: 0.25,
  releaseAlpha: 0.45,
  updateAlpha: 0.35,
} as const)

export function nodeRadius(degree: number): number {
  return Math.min(16, Math.max(6, 6 + 2.2 * Math.sqrt(Math.max(0, degree))))
}

export function nodeDiameter(node: Pick<SimNode, 'radius'>): number {
  return node.radius * 2
}

function finitePosition(value: number | undefined): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

export function assignInitialPositions(nodes: SimNode[], centerId: string | null): void {
  const ordered = [...nodes].sort((a, b) => b.degree - a.degree || a.id.localeCompare(b.id))
  let spiralIndex = 0
  for (const node of ordered) {
    if (node.id === centerId) {
      node.x = 0
      node.y = 0
    } else {
      const angle = spiralIndex * 2.399963229728653
      const distance = 48 + 22 * Math.sqrt(spiralIndex)
      node.x = Math.cos(angle) * distance
      node.y = Math.sin(angle) * distance
      spiralIndex += 1
    }
    node.vx = 0
    node.vy = 0
    node.fx = null
    node.fy = null
  }
}

export function preserveSimulationPositions(previous: Map<string, SimNode>, nodes: SimNode[]): void {
  for (const node of nodes) {
    const old = previous.get(node.id)
    if (!old) continue
    if (finitePosition(old.x)) node.x = old.x
    if (finitePosition(old.y)) node.y = old.y
    if (finitePosition(old.vx)) node.vx = old.vx
    if (finitePosition(old.vy)) node.vy = old.vy
  }
}

export function applyDragConstraint(node: SimNode, x: number, y: number): void {
  Object.assign(node, { x, y, fx: x, fy: y, vx: 0, vy: 0 })
}

export function releaseDragConstraint(node: SimNode): void {
  Object.assign(node, { fx: null, fy: null, vx: 0, vy: 0 })
}

export function buildSimulationData(result: Pick<GraphResult, 'nodes' | 'edges' | 'centerId'>): SimulationData {
  const errors: string[] = []
  const nodeById = new Map<string, SimNode>()
  for (const node of result.nodes) {
    if (!node?.id || !node.label) {
      errors.push('忽略缺少 ID 或名称的节点')
      continue
    }
    if (nodeById.has(node.id)) {
      errors.push(`忽略重复节点 ${node.id}`)
      continue
    }
    nodeById.set(node.id, {
      id: node.id,
      label: node.label,
      kind: node.kind,
      degree: 0,
      radius: nodeRadius(0),
    })
  }

  const neighbors = new Map<string, Set<string>>()
  for (const id of nodeById.keys()) neighbors.set(id, new Set())
  const seenPairs = new Set<string>()
  const links: SimLink[] = []

  for (const edge of result.edges) {
    if (!edge?.id || !edge.fromId || !edge.toId) {
      errors.push('忽略缺少 ID 或端点的关系')
      continue
    }
    if (!nodeById.has(edge.fromId) || !nodeById.has(edge.toId)) {
      errors.push(`忽略端点不存在的关系 ${edge.id}`)
      continue
    }
    if (edge.fromId === edge.toId) continue
    neighbors.get(edge.fromId)?.add(edge.toId)
    neighbors.get(edge.toId)?.add(edge.fromId)
    const pairId = edge.fromId < edge.toId ? `${edge.fromId}::${edge.toId}` : `${edge.toId}::${edge.fromId}`
    if (seenPairs.has(pairId)) continue
    seenPairs.add(pairId)
    links.push({ id: pairId, source: edge.fromId, target: edge.toId })
  }

  const nodes = [...nodeById.values()]
  for (const node of nodes) {
    node.degree = neighbors.get(node.id)?.size || 0
    node.radius = nodeRadius(node.degree)
  }
  for (const link of links) {
    const source = typeof link.source === 'string' ? link.source : link.source.id
    const target = typeof link.target === 'string' ? link.target : link.target.id
    link.leaf = nodeById.get(source)?.degree === 1 || nodeById.get(target)?.degree === 1
  }
  assignInitialPositions(nodes, result.centerId && nodeById.has(result.centerId) ? result.centerId : null)
  return { nodes, links, errors }
}

export function hasFinitePositions(nodes: readonly SimNode[]): boolean {
  return nodes.every((node) => finitePosition(node.x) && finitePosition(node.y))
}

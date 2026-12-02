import {
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
} from 'd3-force'
import type { Simulation } from 'd3-force'
import { GRAPH_PHYSICS, applyDragConstraint, releaseDragConstraint } from '../lib/graph/graphPhysics'
import type { SimLink, SimNode } from '../lib/graph/graphPhysics'

export interface ForceSimulationCallbacks {
  onTick: () => void
  onEnd: () => void
}

export interface SetDataOptions {
  hasPrevious: boolean
  topologyChanged: boolean
}

export function createForceSimulation(callbacks: ForceSimulationCallbacks) {
  const p = GRAPH_PHYSICS
  let destroyed = false
  let suspended = false
  let frame: number | null = null
  let draggingId: string | null = null
  let nodesById = new Map<string, SimNode>()

  const linkForce = forceLink<SimNode, SimLink>([])
    .id((node) => node.id)
    .distance((link) => link.leaf ? p.leafLinkDistance : p.linkDistance)
    .strength((link) => link.leaf ? p.leafLinkStrength : p.linkStrength)
    .iterations(p.linkIterations)

  const simulation: Simulation<SimNode, SimLink> = forceSimulation<SimNode>([])
    .stop()
    .force('charge', forceManyBody<SimNode>()
      .strength(p.chargeStrength)
      .distanceMin(p.chargeDistanceMin)
      .distanceMax(p.chargeDistanceMax))
    .force('link', linkForce)
    .force('collision', forceCollide<SimNode>()
      .radius((node) => node.radius + p.collisionPadding)
      .strength(p.collisionStrength)
      .iterations(p.collisionIterations))
    .force('x', forceX<SimNode>(0).strength(p.centerStrength))
    .force('y', forceY<SimNode>(0).strength(p.centerStrength))
    .velocityDecay(p.velocityDecay)
    .alphaMin(p.alphaMin)
    .alphaDecay(p.alphaDecay)

  function scheduleSync() {
    if (destroyed || suspended || frame !== null) return
    frame = requestAnimationFrame(() => {
      frame = null
      if (destroyed || suspended) return
      callbacks.onTick()
    })
  }

  function applyPositions(previous: Map<string, SimNode>, nodes: SimNode[]) {
    for (const node of nodes) {
      const old = previous.get(node.id)
      if (!old) continue
      if (Number.isFinite(old.x)) node.x = old.x
      if (Number.isFinite(old.y)) node.y = old.y
      if (Number.isFinite(old.vx)) node.vx = old.vx
      if (Number.isFinite(old.vy)) node.vy = old.vy
    }
  }

  simulation.on('tick', scheduleSync)
  simulation.on('end', () => {
    scheduleSync()
    callbacks.onEnd()
  })

  function setData(nodes: SimNode[], links: SimLink[], options: SetDataOptions) {
    if (destroyed) return
    simulation.stop()
    frame !== null && cancelAnimationFrame(frame)
    frame = null
    draggingId = null

    const previous = nodesById
    applyPositions(previous, nodes)
    const copiedLinks = links.map((link) => ({ ...link }))

    nodesById = new Map(nodes.map((node) => [node.id, node]))
    simulation.nodes(nodes)
    linkForce.links([])
    linkForce.links(copiedLinks)

    if (!options.hasPrevious) {
      simulation.alpha(p.initialAlpha).alphaTarget(0)
      for (let index = 0; index < p.warmTicks; index += 1) simulation.tick()
      callbacks.onTick()
      simulation.restart()
      return
    }

    if (options.topologyChanged) {
      simulation.alpha(p.updateAlpha).alphaTarget(0).restart()
    } else {
      callbacks.onTick()
    }
  }

  function startDrag(id: string, x: number, y: number) {
    const node = nodesById.get(id)
    if (!node) return
    draggingId = id
    applyDragConstraint(node, x, y)
    simulation.alpha(Math.max(simulation.alpha(), p.dragAlpha))
      .alphaTarget(p.dragAlphaTarget)
      .restart()
  }

  function dragTo(id: string, x: number, y: number) {
    const node = nodesById.get(id)
    if (!node || draggingId !== id) return
    applyDragConstraint(node, x, y)
  }

  function releaseDrag(id: string) {
    const node = nodesById.get(id)
    if (!node || draggingId !== id) return
    const { x, y } = node
    draggingId = null
    releaseDragConstraint(node)
    node.x = x
    node.y = y
    simulation.alphaTarget(0)
      .alpha(Math.max(simulation.alpha(), p.releaseAlpha))
      .restart()
  }

  function cancelDrag() {
    if (!draggingId) return
    releaseDrag(draggingId)
  }

  function reheat(alpha = p.updateAlpha) {
    if (destroyed) return
    simulation.alpha(Math.max(simulation.alpha(), alpha)).alphaTarget(0).restart()
  }

  function suspend() {
    suspended = true
    simulation.stop()
    if (frame !== null) cancelAnimationFrame(frame)
    frame = null
  }

  function resume() {
    if (destroyed) return
    suspended = false
    if (simulation.alpha() > p.alphaMin || simulation.alphaTarget() > 0) simulation.restart()
  }

  function stop() {
    simulation.alphaTarget(0)
    simulation.stop()
    if (frame !== null) cancelAnimationFrame(frame)
    frame = null
  }

  function destroy() {
    destroyed = true
    stop()
    simulation.on('tick', null)
    simulation.on('end', null)
    nodesById = new Map()
  }

  return {
    simulation,
    get draggingId() { return draggingId },
    get nodesById() { return nodesById },
    setData,
    startDrag,
    dragTo,
    releaseDrag,
    cancelDrag,
    reheat,
    suspend,
    resume,
    stop,
    destroy,
    alpha: () => simulation.alpha(),
    isRunning: () => simulation.alpha() > p.alphaMin && !suspended,
  }
}

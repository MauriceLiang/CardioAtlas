import assert from 'node:assert/strict'
import test from 'node:test'
import { forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY } from 'd3-force'
import {
  GRAPH_PHYSICS,
  applyDragConstraint,
  buildSimulationData,
  nodeRadius,
  preserveSimulationPositions,
  releaseDragConstraint,
} from '../../src/lib/graph/graphPhysics.ts'
import { createQueryGate } from '../../src/lib/graph/queryGate.ts'

function node(id, kind = 'condition') {
  return { id, kind, label: id, sourceIds: ['source.test'], renderMode: 'none', reviewStatus: 'approved' }
}
function edge(id, fromId, toId) {
  return { id, fromId, toId, type: 'MAY_PRESENT_WITH', statementId: 'statement.test', sourceIds: ['source.test'] }
}
function result(nodes, edges, centerId = nodes[0]?.id ?? null) {
  return { key: 'test', nodes, edges, centerId, mode: 'neighborhood' }
}

test('node radius stays finite and within the fixed visual range', () => {
  for (const degree of [0, 1, 4, 9, 25, 100]) {
    const radius = nodeRadius(degree)
    assert.ok(Number.isFinite(radius))
    assert.ok(radius >= 6 && radius <= 16)
  }
  assert.ok(nodeRadius(9) > nodeRadius(1))
})

test('degree counts unique neighbours and parallel edges produce one spring', () => {
  const data = buildSimulationData(result(
    [node('condition.a'), node('condition.b'), node('symptom.c')],
    [
      edge('edge.1', 'condition.a', 'condition.b'),
      edge('edge.2', 'condition.a', 'condition.b'),
      edge('edge.3', 'condition.b', 'symptom.c'),
      edge('edge.self', 'condition.a', 'condition.a'),
    ],
  ))
  const byId = new Map(data.nodes.map((item) => [item.id, item]))
  assert.equal(byId.get('condition.a').degree, 1)
  assert.equal(byId.get('condition.b').degree, 2)
  assert.equal(byId.get('symptom.c').degree, 1)
  assert.equal(data.links.length, 2)
  assert.deepEqual(data.errors, [])
})

test('links touching a degree-one node are marked as leaf links', () => {
  const data = buildSimulationData(result(
    [node('condition.a'), node('condition.b'), node('condition.c'), node('condition.d')],
    [
      edge('edge.ab', 'condition.a', 'condition.b'),
      edge('edge.bc', 'condition.b', 'condition.c'),
      edge('edge.ca', 'condition.c', 'condition.a'),
      edge('edge.cd', 'condition.c', 'condition.d'),
    ],
  ))
  const byId = new Map(data.links.map((item) => [item.id, item]))
  assert.equal(byId.get('condition.a::condition.b').leaf, false)
  assert.equal(byId.get('condition.c::condition.d').leaf, true)
})

test('initial layout is deterministic and keeps the center at the origin', () => {
  const input = result(
    [node('condition.a'), node('condition.b'), node('anatomy.c'), node('symptom.d')],
    [edge('edge.1', 'condition.a', 'condition.b'), edge('edge.2', 'condition.a', 'anatomy.c')],
    'condition.a',
  )
  const first = buildSimulationData(input)
  const second = buildSimulationData(input)
  assert.deepEqual(
    first.nodes.map(({ id, x, y }) => [id, x, y]),
    second.nodes.map(({ id, x, y }) => [id, x, y]),
  )
  const center = first.nodes.find((item) => item.id === 'condition.a')
  assert.equal(center.x, 0)
  assert.equal(center.y, 0)
  assert.ok(first.nodes.every(({ x, y }) => Number.isFinite(x) && Number.isFinite(y)))
})

test('incremental updates preserve positions and velocities of surviving nodes', () => {
  const previousData = buildSimulationData(result([node('condition.a'), node('condition.b')], [edge('edge.1', 'condition.a', 'condition.b')]))
  previousData.nodes[0].x = 42
  previousData.nodes[0].y = -7
  previousData.nodes[0].vx = 3
  previousData.nodes[0].vy = -2
  const previous = new Map(previousData.nodes.map((item) => [item.id, item]))
  const nextData = buildSimulationData(result([node('condition.a'), node('condition.c')], [edge('edge.2', 'condition.a', 'condition.c')]))
  preserveSimulationPositions(previous, nextData.nodes)
  const kept = nextData.nodes.find((item) => item.id === 'condition.a')
  assert.equal(kept.x, 42)
  assert.equal(kept.y, -7)
  assert.equal(kept.vx, 3)
  assert.equal(kept.vy, -2)
  const added = nextData.nodes.find((item) => item.id === 'condition.c')
  assert.ok(Number.isFinite(added.x) && Number.isFinite(added.y))
})

test('invalid graph data is reported without inventing nodes or relations', () => {
  const data = buildSimulationData(result(
    [node('condition.a'), node('condition.a'), node('condition.b')],
    [edge('edge.missing', 'condition.a', 'condition.unknown'), edge('edge.self', 'condition.a', 'condition.a')],
  ))
  assert.equal(data.nodes.length, 2)
  assert.equal(data.links.length, 0)
  assert.equal(data.errors.length, 2)
})

test('simulation objects do not mutate the API edge objects or evidence', () => {
  const edges = [edge('edge.1', 'condition.a', 'condition.b'), edge('edge.2', 'condition.b', 'symptom.c')]
  const snapshot = JSON.parse(JSON.stringify(edges))
  const data = buildSimulationData(result(
    [node('condition.a'), node('condition.b'), node('symptom.c')],
    edges,
  ))
  const simulation = forceSimulation(data.nodes)
    .force('link', forceLink(data.links).id((item) => item.id))
    .stop()
  for (let index = 0; index < 40; index += 1) simulation.tick()
  simulation.stop()
  assert.deepEqual(edges, snapshot)
  assert.ok(typeof data.links[0].source === 'object')
})

test('fixed forces converge with finite, non-overlapping positions', () => {
  const p = GRAPH_PHYSICS
  const nodes = Array.from({ length: 24 }, (_, index) => node(`condition.n${index}`))
  const edges = Array.from({ length: 30 }, (_, index) =>
    edge(`edge.${index}`, `condition.n${index % 24}`, `condition.n${(index * 3 + 1) % 24}`))
  const data = buildSimulationData(result(nodes, edges, 'condition.n0'))
  const simulation = forceSimulation(data.nodes)
    .force('charge', forceManyBody().strength(p.chargeStrength).distanceMin(p.chargeDistanceMin).distanceMax(p.chargeDistanceMax))
    .force('link', forceLink(data.links).id((item) => item.id).distance(p.linkDistance).strength(p.linkStrength))
    .force('collision', forceCollide().radius((item) => item.radius + p.collisionPadding).strength(p.collisionStrength).iterations(p.collisionIterations))
    .force('x', forceX(0).strength(p.centerStrength))
    .force('y', forceY(0).strength(p.centerStrength))
    .velocityDecay(p.velocityDecay)
    .stop()
  simulation.alpha(1)
  for (let index = 0; index < 300; index += 1) simulation.tick()
  simulation.stop()
  for (const item of data.nodes) {
    assert.ok(Number.isFinite(item.x) && Number.isFinite(item.y))
  }
  let minimumGap = Infinity
  for (let left = 0; left < data.nodes.length; left += 1) {
    for (let right = left + 1; right < data.nodes.length; right += 1) {
      const a = data.nodes[left]
      const b = data.nodes[right]
      const distance = Math.hypot(a.x - b.x, a.y - b.y)
      minimumGap = Math.min(minimumGap, distance - (a.radius + b.radius))
    }
  }
  assert.ok(minimumGap > -2, `nodes overlap by ${minimumGap}`)
  assert.ok(simulation.alpha() < 0.05)
})

test('drag constraints are applied and released without resetting the node position', () => {
  const data = buildSimulationData(result([node('condition.a')], [], 'condition.a'))
  const item = data.nodes[0]
  applyDragConstraint(item, 12, -8)
  assert.equal(item.fx, 12)
  assert.equal(item.fy, -8)
  assert.equal(item.vx, 0)
  assert.equal(item.vy, 0)
  releaseDragConstraint(item)
  assert.equal(item.fx, null)
  assert.equal(item.fy, null)
  assert.equal(item.x, 12)
  assert.equal(item.y, -8)
})

test('query gate makes replaced responses stale', () => {
  const gate = createQueryGate()
  const first = gate.begin()
  const second = gate.begin()
  assert.equal(gate.isCurrent(first), false)
  assert.equal(gate.isCurrent(second), true)
  gate.invalidate()
  assert.equal(gate.isCurrent(second), false)
})

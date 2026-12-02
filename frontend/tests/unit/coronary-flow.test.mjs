import assert from 'node:assert/strict'
import test from 'node:test'
import {
  CORONARY_LAD_ROUTE_IDS,
  CORONARY_RCA_ROUTE_IDS,
  CORONARY_SCENARIOS,
  CORONARY_SCENARIO_IDS,
  OCCLUDED_FLOW_OPACITY,
  OCCLUDED_UPSTREAM_SPEED_FACTOR,
  OBSTRUCTED_FLOW_OPACITY,
  OBSTRUCTED_FLOW_PARTICLE_RATIO,
  PARTIAL_FLOW_SPEED_FACTOR,
  flowColorFactor,
  flowOpacityFactor,
  flowPasses,
  flowSpeedFactor,
  getCoronaryScenario,
  hasBlockage,
  isAffectedRoute,
  isComparablePhase,
  lesionAnchor,
  nearestRouteFraction,
  visibleParticleCount,
} from '../../src/lib/coronaryFlow.ts'

test('preset scenarios cover normal, LAD and RCA with partial and complete blockage', () => {
  assert.deepEqual([...CORONARY_SCENARIO_IDS], [
    'normal',
    'lad-partial',
    'lad-occlusion',
    'rca-partial',
    'rca-occlusion',
  ])
  assert.equal(CORONARY_SCENARIOS.normal.degree, null)
  assert.deepEqual([...CORONARY_SCENARIOS['lad-partial'].routeIds], [...CORONARY_LAD_ROUTE_IDS])
  assert.deepEqual([...CORONARY_SCENARIOS['lad-occlusion'].routeIds], [...CORONARY_LAD_ROUTE_IDS])
  assert.deepEqual([...CORONARY_SCENARIOS['rca-partial'].routeIds], [...CORONARY_RCA_ROUTE_IDS])
  assert.equal(CORONARY_SCENARIOS['rca-occlusion'].degree, 'complete')
  assert.equal(getCoronaryScenario('unknown').id, 'normal')
})

test('hasBlockage and route assignment follow the selected scenario', () => {
  assert.equal(hasBlockage(CORONARY_SCENARIOS.normal), false)
  assert.equal(hasBlockage(CORONARY_SCENARIOS['lad-partial']), true)
  assert.equal(isAffectedRoute('left-coronary-to-lad-diagonal-a', CORONARY_SCENARIOS['lad-partial']), true)
  assert.equal(isAffectedRoute('left-coronary-to-lad-diagonal-b', CORONARY_SCENARIOS['lad-occlusion']), true)
  assert.equal(isAffectedRoute('right-coronary-to-marginal', CORONARY_SCENARIOS['lad-partial']), false)
  assert.equal(isAffectedRoute('right-coronary-to-marginal', CORONARY_SCENARIOS['rca-partial']), true)
  assert.equal(isAffectedRoute('great-cardiac-vein-to-ra', CORONARY_SCENARIOS['rca-partial']), false)
})

test('comparison renders both passes, single view renders only the blocked pass', () => {
  assert.deepEqual(flowPasses(true), ['normal', 'obstructed'])
  assert.deepEqual(flowPasses(false), ['obstructed'])
})

test('partial narrowing slows, thins and dims only affected routes', () => {
  assert.equal(flowSpeedFactor('normal', true, 'partial'), 1)
  assert.equal(flowSpeedFactor('obstructed', false, 'partial'), 1)
  assert.equal(flowSpeedFactor('obstructed', true, 'partial'), PARTIAL_FLOW_SPEED_FACTOR)
  assert.equal(flowOpacityFactor('obstructed', true, 'partial'), OBSTRUCTED_FLOW_OPACITY)
  assert.equal(flowColorFactor('obstructed', true, 'partial'), 0.62)
  assert.equal(visibleParticleCount(6, 'normal', true, 'partial'), 6)
  assert.equal(visibleParticleCount(6, 'obstructed', false, 'partial'), 6)
  assert.equal(visibleParticleCount(6, 'obstructed', true, 'partial'), Math.ceil(6 * OBSTRUCTED_FLOW_PARTICLE_RATIO))
  assert.equal(visibleParticleCount(1, 'obstructed', true, 'partial'), 1)
})

test('complete occlusion keeps upstream particles and dims the route further', () => {
  assert.equal(flowSpeedFactor('obstructed', true, 'complete'), OCCLUDED_UPSTREAM_SPEED_FACTOR)
  assert.equal(flowOpacityFactor('obstructed', true, 'complete'), OCCLUDED_FLOW_OPACITY)
  assert.equal(flowColorFactor('obstructed', true, 'complete'), 0.48)
  assert.equal(visibleParticleCount(6, 'obstructed', true, 'complete'), 6, 'downstream particles are hidden by the lesion cutoff, not by count')
  assert.equal(visibleParticleCount(6, 'obstructed', false, 'complete'), 6)
})

test('comparison applies to arterial supply and myocardial microcirculation only', () => {
  assert.equal(isComparablePhase('coronary-arterial-supply'), true)
  assert.equal(isComparablePhase('myocardial-microcirculation'), true)
  assert.equal(isComparablePhase('coronary-venous-return'), false)
  assert.equal(isComparablePhase('left-heart-aortic-output'), false)
  assert.equal(isComparablePhase(null), false)
})

test('lesion anchor samples a real route point and tangent', () => {
  const points = [[0, 0, 0], [2, 0, 0], [4, 0, 0]]
  const middle = lesionAnchor(points, 0.5)
  assert.deepEqual(middle?.point, [2, 0, 0])
  assert.deepEqual(middle?.tangent, [1, 0, 0])
  assert.deepEqual(lesionAnchor(points, -1)?.point, [0, 0, 0])
  assert.deepEqual(lesionAnchor(points, 2)?.point, [4, 0, 0])
  assert.equal(lesionAnchor([[0, 0, 0]], 0.6), null)
})

test('second LAD route projects the same lesion to its nearest point', () => {
  const route = [[0, 0, 0], [1, 1, 0], [2, 2, 0], [3, 3, 0]]
  assert.equal(nearestRouteFraction(route, [2, 2, 0]), 2 / 3)
  assert.equal(nearestRouteFraction(route, [-5, -5, 0]), 0)
  assert.equal(nearestRouteFraction([[0, 0, 0]], [1, 1, 1]), 0)
  assert.ok(CORONARY_SCENARIOS['lad-partial'].lesionFraction > 0 && CORONARY_SCENARIOS['lad-partial'].lesionFraction < 1)
  assert.ok(CORONARY_SCENARIOS['rca-partial'].lesionFraction > 0 && CORONARY_SCENARIOS['rca-partial'].lesionFraction < 1)
})

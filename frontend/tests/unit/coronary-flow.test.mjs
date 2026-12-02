import assert from 'node:assert/strict'
import test from 'node:test'
import {
  CORONARY_LESION,
  OBSTRUCTED_FLOW_OPACITY,
  OBSTRUCTED_FLOW_PARTICLE_RATIO,
  OBSTRUCTED_FLOW_SPEED_FACTOR,
  OBSTRUCTED_ROUTE_IDS,
  flowOpacityFactor,
  flowPasses,
  flowSpeedFactor,
  isComparablePhase,
  isObstructedRoute,
  lesionAnchor,
  visibleParticleCount,
} from '../../src/lib/coronaryFlow.ts'

test('comparison renders both passes, single states render one', () => {
  assert.deepEqual(flowPasses('compare'), ['normal', 'obstructed'])
  assert.deepEqual(flowPasses('normal'), ['normal'])
  assert.deepEqual(flowPasses('obstructed'), ['obstructed'])
})

test('only the left anterior descending routes carry the obstruction', () => {
  assert.deepEqual([...OBSTRUCTED_ROUTE_IDS], [
    'left-coronary-to-lad-diagonal-a',
    'left-coronary-to-lad-diagonal-b',
  ])
  assert.equal(isObstructedRoute('left-coronary-to-lad-diagonal-a'), true)
  assert.equal(isObstructedRoute('right-coronary-to-marginal'), false)
  assert.equal(isObstructedRoute('great-cardiac-vein-to-ra'), false)
})

test('obstructed flow slows, thins and dims only affected routes', () => {
  assert.equal(flowSpeedFactor('normal', true), 1)
  assert.equal(flowSpeedFactor('obstructed', true), OBSTRUCTED_FLOW_SPEED_FACTOR)
  assert.equal(flowSpeedFactor('obstructed', false), 1)
  assert.equal(flowOpacityFactor('obstructed', true), OBSTRUCTED_FLOW_OPACITY)
  assert.equal(flowOpacityFactor('obstructed', false), 1)
  assert.equal(visibleParticleCount(6, 'normal', true), 6)
  assert.equal(visibleParticleCount(6, 'obstructed', false), 6)
  assert.equal(visibleParticleCount(6, 'obstructed', true), Math.ceil(6 * OBSTRUCTED_FLOW_PARTICLE_RATIO))
  assert.equal(visibleParticleCount(1, 'obstructed', true), 1)
})

test('coronary comparison applies to arterial supply and myocardial microcirculation only', () => {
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
  const start = lesionAnchor(points, -1)
  assert.deepEqual(start?.point, [0, 0, 0])
  const end = lesionAnchor(points, 2)
  assert.deepEqual(end?.point, [4, 0, 0])
  assert.equal(lesionAnchor([[0, 0, 0]], 0.6), null)
  assert.ok(CORONARY_LESION.fraction > 0 && CORONARY_LESION.fraction < 1)
  assert.ok(OBSTRUCTED_ROUTE_IDS.includes(CORONARY_LESION.routeId))
})

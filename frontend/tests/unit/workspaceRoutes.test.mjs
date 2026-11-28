import assert from 'node:assert/strict'
import test from 'node:test'
import {
  legacyExploreFlowTarget,
  legacyFlowTarget,
  legacySymptomsTarget,
  legacyTopicsTarget,
  resolveFlowRoute,
  workspaceNavigation,
} from '../../src/lib/workspaceRoutes.mjs'

const phases = [
  { phaseId: 'whole-start', mode: 'whole' },
  { phaseId: 'whole-next', mode: 'whole' },
  { phaseId: 'coronary-start', mode: 'coronary' },
]

test('workspace navigation exposes five unique destinations in the specified order', () => {
  assert.deepEqual(workspaceNavigation.map(({ label }) => label), [
    '心脏探索', '血流演示', '医学百科', '知识图谱', '智能问答',
  ])
  assert.equal(new Set(workspaceNavigation.map(({ workspace }) => workspace)).size, 5)
  assert.equal(new Set(workspaceNavigation.map(({ to }) => to)).size, 5)
})

test('flow route accepts only a phase belonging to the selected manifest mode', () => {
  assert.deepEqual(resolveFlowRoute('coronary', 'coronary-start', phases), {
    mode: 'coronary', phaseId: 'coronary-start',
  })
  assert.deepEqual(resolveFlowRoute('coronary', 'whole-next', phases), {
    mode: 'coronary', phaseId: 'coronary-start',
  })
  assert.deepEqual(resolveFlowRoute('unknown', 'missing', phases), {
    mode: 'whole', phaseId: 'whole-start',
  })
})

test('legacy paths preserve only supported state and point to the new workspaces', () => {
  assert.deepEqual(legacySymptomsTarget({ symptomId: 'symptom.chest_discomfort', q: 'discard' }), {
    path: '/atlas/symptoms', query: { symptomId: 'symptom.chest_discomfort' },
  })
  assert.deepEqual(legacyTopicsTarget({ topicId: 'topic.coronary', audience: 'professional', extra: 'discard' }), {
    path: '/atlas/topics', query: { topicId: 'topic.coronary', audience: 'professional' },
  })
  assert.deepEqual(legacyTopicsTarget({ topicId: 'topic.coronary', audience: 'unknown' }), {
    path: '/atlas/topics', query: { topicId: 'topic.coronary' },
  })
  assert.deepEqual(legacyFlowTarget(), { path: '/flow', query: { mode: 'whole' } })
  assert.deepEqual(legacyFlowTarget({ mode: 'coronary', phase: 'coronary-start', step: '3' }), {
    path: '/flow', query: { mode: 'coronary', phase: 'coronary-start' },
  })
  assert.deepEqual(legacyExploreFlowTarget({ demo: 'coronary_stenosis', step: 'narrowed' }), {
    path: '/flow', query: { mode: 'whole' },
  })
  assert.equal(legacyExploreFlowTarget({ demo: 'not-a-demo' }), null)
})

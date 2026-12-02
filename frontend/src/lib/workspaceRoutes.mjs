const legacyFlowDemoIds = new Set([
  'heart_flow',
  'coronary_flow',
  'coronary_cfd',
  'coronary_stenosis',
])

export const workspaceNavigation = [
  { workspace: 'explore', label: '心脏探索', to: '/explore' },
  { workspace: 'flow', label: '血流演示', to: '/flow' },
  { workspace: 'atlas', label: '医学百科', to: '/atlas' },
  { workspace: 'graph', label: '知识图谱', to: '/graph' },
  { workspace: 'assistant', label: '智能问答', to: '/assistant' },
]

function queryString(value) {
  return typeof value === 'string' ? value : ''
}

export function resolveFlowRoute(modeValue, phaseValue, phases) {
  const mode = modeValue === 'coronary' || modeValue === 'whole' ? modeValue : 'whole'
  const eligiblePhases = Array.isArray(phases)
    ? phases.filter((phase) => phase && phase.mode === mode && typeof phase.phaseId === 'string')
    : []
  const requestedPhase = queryString(phaseValue)
  const phase = eligiblePhases.find((candidate) => candidate.phaseId === requestedPhase) || eligiblePhases[0]

  return { mode, phaseId: phase?.phaseId || '' }
}

export function legacySymptomsTarget(query = {}) {
  const entityId = queryString(query.symptomId)
  return {
    path: '/atlas',
    query: entityId ? { entityId } : {},
  }
}

export function legacyFlowTarget(query = {}) {
  const mode = query.mode === 'coronary' ? 'coronary' : 'whole'
  const phase = queryString(query.phase)
  return {
    path: '/flow',
    query: { mode, ...(phase ? { phase } : {}) },
  }
}

export function legacyExploreFlowTarget(query = {}) {
  if (!legacyFlowDemoIds.has(queryString(query.demo))) return null
  return legacyFlowTarget()
}

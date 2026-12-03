export type FlowRouteMode = 'whole' | 'coronary'
export type FlowRoutePhase = { phaseId: string; mode: string }
export const workspaceNavigation: readonly {
  workspace: 'explore' | 'flow' | 'atlas' | 'graph' | 'assistant'
  label: string
  to: string
}[]

export function resolveFlowRoute(
  modeValue: unknown,
  phaseValue: unknown,
  phases: readonly FlowRoutePhase[],
): { mode: FlowRouteMode; phaseId: string }

export function legacySymptomsTarget(query?: Record<string, unknown>): {
  path: '/atlas'
  query: Record<string, string>
}

export function legacyFlowTarget(query?: Record<string, unknown>): {
  path: '/flow'
  query: { mode: FlowRouteMode; phase?: string }
}

export function legacyExploreFlowTarget(query?: Record<string, unknown>): {
  path: '/flow'
  query: { mode: 'coronary' }
} | null

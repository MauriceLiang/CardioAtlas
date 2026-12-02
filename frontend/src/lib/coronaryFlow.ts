export type CoronaryFlowState = 'normal' | 'obstructed' | 'compare'
export type CoronaryFlowPass = 'normal' | 'obstructed'

export const CORONARY_LESION = {
  routeId: 'left-coronary-to-lad-diagonal-a',
  fraction: 0.6,
  label: '左前降支斑块示意',
} as const

export const OBSTRUCTED_ROUTE_IDS = [
  'left-coronary-to-lad-diagonal-a',
  'left-coronary-to-lad-diagonal-b',
] as const

export const COMPARABLE_PHASE_IDS = [
  'coronary-arterial-supply',
  'myocardial-microcirculation',
] as const

export const OBSTRUCTED_FLOW_SPEED_FACTOR = 0.45
export const OBSTRUCTED_FLOW_PARTICLE_RATIO = 0.4
export const OBSTRUCTED_FLOW_OPACITY = 0.55

export function isObstructedRoute(routeId: string): boolean {
  return (OBSTRUCTED_ROUTE_IDS as readonly string[]).includes(routeId)
}

export function isComparablePhase(phaseId: string | null | undefined): boolean {
  return Boolean(phaseId) && (COMPARABLE_PHASE_IDS as readonly string[]).includes(phaseId as string)
}

export function flowPasses(state: CoronaryFlowState): CoronaryFlowPass[] {
  return state === 'compare' ? ['normal', 'obstructed'] : [state]
}

export function flowSpeedFactor(pass: CoronaryFlowPass, obstructedRoute: boolean): number {
  return pass === 'obstructed' && obstructedRoute ? OBSTRUCTED_FLOW_SPEED_FACTOR : 1
}

export function flowOpacityFactor(pass: CoronaryFlowPass, obstructedRoute: boolean): number {
  return pass === 'obstructed' && obstructedRoute ? OBSTRUCTED_FLOW_OPACITY : 1
}

export function visibleParticleCount(total: number, pass: CoronaryFlowPass, obstructedRoute: boolean): number {
  if (pass !== 'obstructed' || !obstructedRoute) return total
  return Math.max(1, Math.ceil(total * OBSTRUCTED_FLOW_PARTICLE_RATIO))
}

export function lesionAnchor(
  points: ReadonlyArray<readonly [number, number, number]>,
  fraction = CORONARY_LESION.fraction,
): { point: [number, number, number]; tangent: [number, number, number] } | null {
  if (points.length < 2) return null
  const clamped = Math.min(Math.max(fraction, 0), 1)
  const cursor = clamped * (points.length - 1)
  const before = Math.floor(cursor)
  const after = Math.min(before + 1, points.length - 1)
  const t = cursor - before
  const from = points[before]
  const to = points[after]
  const point: [number, number, number] = [
    from[0] + (to[0] - from[0]) * t,
    from[1] + (to[1] - from[1]) * t,
    from[2] + (to[2] - from[2]) * t,
  ]
  const dx = to[0] - from[0]
  const dy = to[1] - from[1]
  const dz = to[2] - from[2]
  const length = Math.hypot(dx, dy, dz)
  const tangent: [number, number, number] = length > 1e-9
    ? [dx / length, dy / length, dz / length]
    : [0, 0, 1]
  return { point, tangent }
}

export type CoronaryScenarioId =
  | 'normal'
  | 'lad-partial'
  | 'lad-occlusion'
  | 'rca-partial'
  | 'rca-occlusion'
export type CoronaryFlowPass = 'normal' | 'obstructed'
export type BlockageBranch = 'lad' | 'rca'
export type BlockageDegree = 'partial' | 'complete'

export interface CoronaryScenario {
  id: CoronaryScenarioId
  label: string
  shortLabel: string
  branch: BlockageBranch | null
  degree: BlockageDegree | null
  routeIds: readonly string[]
  lesionRouteId: string | null
  lesionFraction: number
  territory: string
  explanation: string
  flowEffect: string
  supplyEffect: string
  symptoms: string
  urgency: 'routine' | 'emergency'
}

export const CORONARY_LAD_ROUTE_IDS = [
  'left-coronary-to-lad-diagonal-a',
  'left-coronary-to-lad-diagonal-b',
] as const

export const CORONARY_RCA_ROUTE_IDS = [
  'right-coronary-to-marginal',
] as const

export const COMPARABLE_PHASE_IDS = [
  'coronary-arterial-supply',
  'myocardial-microcirculation',
] as const

export const OBSTRUCTED_FLOW_PARTICLE_RATIO = 0.4
export const OBSTRUCTED_FLOW_OPACITY = 0.55
export const OCCLUDED_FLOW_OPACITY = 0.42
export const PARTIAL_FLOW_SPEED_FACTOR = 0.45
export const OCCLUDED_UPSTREAM_SPEED_FACTOR = 0.7

export const CORONARY_SCENARIOS: Record<CoronaryScenarioId, CoronaryScenario> = {
  normal: {
    id: 'normal',
    label: '正常血流',
    shortLabel: '正常',
    branch: null,
    degree: null,
    routeIds: [],
    lesionRouteId: null,
    lesionFraction: 0,
    territory: '全部心肌',
    explanation: '冠状动脉通畅，血流连续。',
    flowEffect: '血流连续',
    supplyEffect: '与心肌需要相匹配',
    symptoms: '通常没有由冠脉供血不足引起的症状。',
    urgency: 'routine',
  },
  'lad-partial': {
    id: 'lad-partial',
    label: '左前降支部分狭窄',
    shortLabel: '左前降支狭窄',
    branch: 'lad',
    degree: 'partial',
    routeIds: CORONARY_LAD_ROUTE_IDS,
    lesionRouteId: CORONARY_LAD_ROUTE_IDS[0],
    lesionFraction: 0.6,
    territory: '左心室前壁和室间隔前部（心脏前壁及两心室之间的隔墙）',
    explanation: '斑块使左前降支管腔变窄。',
    flowEffect: '血流仍能通过，但下游减少。',
    supplyEffect: '活动或情绪激动时可能不足',
    symptoms: '可能在活动时出现胸闷、胸痛或气促；也可能没有明显症状。',
    urgency: 'routine',
  },
  'lad-occlusion': {
    id: 'lad-occlusion',
    label: '左前降支完全闭塞',
    shortLabel: '左前降支闭塞',
    branch: 'lad',
    degree: 'complete',
    routeIds: CORONARY_LAD_ROUTE_IDS,
    lesionRouteId: CORONARY_LAD_ROUTE_IDS[0],
    lesionFraction: 0.6,
    territory: '左心室前壁和室间隔前部（心脏前壁及两心室之间的隔墙）',
    explanation: '斑块或血栓使左前降支完全阻塞。',
    flowEffect: '该支血管的下游血流中断。',
    supplyEffect: '该区域可能供血不足',
    symptoms: '可能出现持续胸痛、气促、冷汗或恶心等急症表现。',
    urgency: 'emergency',
  },
  'rca-partial': {
    id: 'rca-partial',
    label: '右冠状动脉部分狭窄',
    shortLabel: '右冠状动脉狭窄',
    branch: 'rca',
    degree: 'partial',
    routeIds: CORONARY_RCA_ROUTE_IDS,
    lesionRouteId: CORONARY_RCA_ROUTE_IDS[0],
    lesionFraction: 0.45,
    territory: '右心室、左心室下壁，以及部分人的心跳传导系统',
    explanation: '斑块使右冠状动脉管腔变窄。',
    flowEffect: '血流仍能通过，但下游减少。',
    supplyEffect: '活动或情绪激动时可能不足',
    symptoms: '可能在活动时出现胸闷、胸痛或气促；也可能没有明显症状。',
    urgency: 'routine',
  },
  'rca-occlusion': {
    id: 'rca-occlusion',
    label: '右冠状动脉完全闭塞',
    shortLabel: '右冠状动脉闭塞',
    branch: 'rca',
    degree: 'complete',
    routeIds: CORONARY_RCA_ROUTE_IDS,
    lesionRouteId: CORONARY_RCA_ROUTE_IDS[0],
    lesionFraction: 0.45,
    territory: '右心室、左心室下壁，以及部分人的心跳传导系统',
    explanation: '斑块或血栓使右冠状动脉完全阻塞。',
    flowEffect: '该支血管的下游血流中断。',
    supplyEffect: '该区域可能供血不足',
    symptoms: '可能出现持续胸痛、气促、冷汗或恶心等急症表现。',
    urgency: 'emergency',
  },
}

export const CORONARY_SCENARIO_IDS = [
  'normal',
  'lad-partial',
  'lad-occlusion',
  'rca-partial',
  'rca-occlusion',
] as const satisfies readonly CoronaryScenarioId[]

export function getCoronaryScenario(id: string | null | undefined): CoronaryScenario {
  return CORONARY_SCENARIOS[id as CoronaryScenarioId] ?? CORONARY_SCENARIOS.normal
}

export function hasBlockage(scenario: CoronaryScenario): boolean {
  return scenario.degree !== null
}

export function isAffectedRoute(routeId: string, scenario: CoronaryScenario): boolean {
  return (scenario.routeIds as readonly string[]).includes(routeId)
}

export function isComparablePhase(phaseId: string | null | undefined): boolean {
  return Boolean(phaseId) && (COMPARABLE_PHASE_IDS as readonly string[]).includes(phaseId as string)
}

export function flowPasses(compare: boolean): CoronaryFlowPass[] {
  return compare ? ['normal', 'obstructed'] : ['obstructed']
}

export function flowSpeedFactor(
  pass: CoronaryFlowPass,
  affectedRoute: boolean,
  degree: BlockageDegree | null,
): number {
  if (pass !== 'obstructed' || !affectedRoute || !degree) return 1
  return degree === 'complete' ? OCCLUDED_UPSTREAM_SPEED_FACTOR : PARTIAL_FLOW_SPEED_FACTOR
}

export function flowOpacityFactor(
  pass: CoronaryFlowPass,
  affectedRoute: boolean,
  degree: BlockageDegree | null,
): number {
  if (pass !== 'obstructed' || !affectedRoute || !degree) return 1
  return degree === 'complete' ? OCCLUDED_FLOW_OPACITY : OBSTRUCTED_FLOW_OPACITY
}

export function flowColorFactor(
  pass: CoronaryFlowPass,
  affectedRoute: boolean,
  degree: BlockageDegree | null,
): number {
  if (pass !== 'obstructed' || !affectedRoute || !degree) return 1
  return degree === 'complete' ? 0.48 : 0.62
}

export function visibleParticleCount(
  total: number,
  pass: CoronaryFlowPass,
  affectedRoute: boolean,
  degree: BlockageDegree | null,
): number {
  if (pass !== 'obstructed' || !affectedRoute) return total
  if (degree === 'complete') return total
  return Math.max(1, Math.ceil(total * OBSTRUCTED_FLOW_PARTICLE_RATIO))
}

export function lesionAnchor(
  points: ReadonlyArray<readonly [number, number, number]>,
  fraction: number,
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

export function nearestRouteFraction(
  points: ReadonlyArray<readonly [number, number, number]>,
  target: readonly [number, number, number],
): number {
  if (points.length < 2) return 0
  let bestIndex = 0
  let bestDistance = Number.POSITIVE_INFINITY
  for (let index = 0; index < points.length; index += 1) {
    const [x, y, z] = points[index]
    const distance = (x - target[0]) ** 2 + (y - target[1]) ** 2 + (z - target[2]) ** 2
    if (distance < bestDistance) {
      bestDistance = distance
      bestIndex = index
    }
  }
  return bestIndex / (points.length - 1)
}

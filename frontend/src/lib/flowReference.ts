export const FLOW_REFERENCE_PHASES: Readonly<Record<string, readonly string[]>> = {
  'myocardial-microcirculation': ['coronary-arterial-supply', 'coronary-venous-return'],
}

export function referencePhaseIds(phaseId: string): readonly string[] {
  return FLOW_REFERENCE_PHASES[phaseId] ?? []
}

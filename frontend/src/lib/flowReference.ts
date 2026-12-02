export const FLOW_REFERENCE_PHASES: Readonly<Record<string, readonly string[]>> = {
  'pulmonary-gas-exchange': ['right-heart-pulmonary-outflow', 'pulmonary-venous-return'],
  'systemic-microcirculation-return': ['systemic-aortic-output', 'systemic-venous-return'],
  'myocardial-microcirculation': ['coronary-arterial-supply', 'coronary-venous-return'],
}

export function referencePhaseIds(phaseId: string): readonly string[] {
  return FLOW_REFERENCE_PHASES[phaseId] ?? []
}

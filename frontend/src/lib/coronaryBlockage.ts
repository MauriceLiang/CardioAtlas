export const CORONARY_ARTERY_MESH_LABELS: Readonly<Record<string, string>> = {
  VH_M_left_coronary_artery: '左冠状动脉主干',
  VH_M_right_coronary_artery: '右冠状动脉主干',
  VH_M_left_anterior_descending_artery: '左前降支',
  VH_M_diagonal_branch_of_anterior_descending_branch_of_left_coronary_artery: '对角支',
  VH_M_diagonal_branch_of_left_anterior_descending_artery: '对角支',
  VH_M_left_marginal_branch: '左缘支',
  VH_M_right_marginal_artery: '右缘支',
  VH_M_right_posterior_descending_artery: '后降支',
}

export interface BlockagePoint {
  id: string
  meshName: string
  point: [number, number, number]
  label: string
}

export function isCoronaryArteryMesh(meshName: string): boolean {
  return Object.hasOwn(CORONARY_ARTERY_MESH_LABELS, meshName)
}

export function coronaryArteryLabel(meshName: string): string {
  return CORONARY_ARTERY_MESH_LABELS[meshName] ?? meshName
}

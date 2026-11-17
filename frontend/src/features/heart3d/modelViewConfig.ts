import modelManifest from '../../../../data/assets/model_asset_manifest.json'

export const heartCoreMeshNames = new Set(
  modelManifest.asset.meshes
    .filter((mesh) => mesh.sourceAsset === 'heart')
    .map((mesh) => mesh.name),
)

export const heartChamberMeshNames = new Set([
  'VH_M_left_cardiac_atrium',
  'VH_M_right_cardiac_atrium',
  'VH_M_heart_right_ventricle',
  'VH_M_heart_left_ventricle',
])

export const peripheralMeshNames = new Set([
  'VH_M_brachiocephalic_artery_a',
  'VH_M_brachiocephalic_artery_b',
  'VH_M_left_common_carotid_artery_a',
  'VH_M_left_common_carotid_artery_b',
  'VH_M_left_subclavian_artery_a',
  'VH_M_left_subclavian_artery_b',
  'VH_M_brachiocephalic_vein_L',
  'VH_M_brachiocephalic_vein_R',
  'VH_M_descending_aorta_b',
  'VH_M_inferior_vena_cava_b',
])

export function createInitialMeshVisibility() {
  return Object.fromEntries(
    modelManifest.asset.meshes.map((mesh) => [mesh.name, !peripheralMeshNames.has(mesh.name)]),
  ) as Record<string, boolean>
}

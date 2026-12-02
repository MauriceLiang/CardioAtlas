import assert from 'node:assert/strict'
import test from 'node:test'
import {
  CORONARY_ARTERY_MESH_LABELS,
  coronaryArteryLabel,
  isCoronaryArteryMesh,
} from '../../src/lib/coronaryBlockage.ts'

test('only coronary artery meshes are accepted for blockage markers', () => {
  for (const meshName of Object.keys(CORONARY_ARTERY_MESH_LABELS)) {
    assert.equal(isCoronaryArteryMesh(meshName), true)
  }
  assert.equal(isCoronaryArteryMesh('VH_M_heart_left_ventricle'), false)
  assert.equal(isCoronaryArteryMesh('VH_M_coronary_sinus'), false)
  assert.equal(isCoronaryArteryMesh('VH_M_great_cardiac_vein'), false)
})

test('coronary mesh labels are human-readable and stable', () => {
  assert.equal(coronaryArteryLabel('VH_M_left_anterior_descending_artery'), '左前降支')
  assert.equal(coronaryArteryLabel('VH_M_right_coronary_artery'), '右冠状动脉主干')
  assert.equal(coronaryArteryLabel('VH_M_unknown_artery'), 'VH_M_unknown_artery')
})

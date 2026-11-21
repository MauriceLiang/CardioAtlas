import assert from 'node:assert/strict'
import test from 'node:test'
import { createMeshEntityIds, createVisualActionLinks } from '../../src/lib/visualTargets.mjs'

test('only non-empty approved mesh mappings become 3D destinations', () => {
  const result = createMeshEntityIds([
    { entityId: 'anatomy.left_coronary', renderMode: 'mesh', meshNames: ['mesh_lca'] },
    { entityId: 'anatomy.diagram', renderMode: 'diagram', meshNames: ['mesh_diagram'] },
    { entityId: 'anatomy.none', renderMode: 'none', meshNames: ['mesh_unapproved'] },
    { entityId: 'anatomy.empty', renderMode: 'mesh', meshNames: [] },
    { entityId: '', renderMode: 'mesh', meshNames: ['mesh_without_id'] },
    { entityId: 'anatomy.left_coronary', renderMode: 'mesh', meshNames: ['mesh_lca_2'] },
  ])

  assert.deepEqual([...result], ['anatomy.left_coronary'])
})

test('visual action links require approved entities and matching visual destinations', () => {
  const allowed = {
    entityIds: new Set(['anatomy.left_coronary', 'mechanism.stenosis']),
    meshEntityIds: new Set(['anatomy.left_coronary']),
    sceneIds: new Set(['scene.stenosis']),
  }
  const links = createVisualActionLinks([
    { type: 'focus_mesh', targetId: 'anatomy.left_coronary' },
    { type: 'highlight_mesh', targetId: 'anatomy.left_coronary' },
    { type: 'focus_mesh', targetId: 'anatomy.unapproved' },
    { type: 'focus_mesh', targetId: 'mechanism.stenosis' },
    { type: 'open_mechanism', targetId: 'mechanism.stenosis', sceneId: 'scene.stenosis', parameters: { step: 'narrowed' } },
    { type: 'show_diagram', targetId: 'mechanism.stenosis', sceneId: 'scene.unknown' },
    { type: 'open_mechanism', targetId: 'mechanism.stenosis' },
    { type: 'unknown', targetId: 'anatomy.left_coronary', sceneId: 'scene.stenosis' },
  ], allowed)

  assert.deepEqual(links, [
    { label: '在 3D 模型中定位', to: { path: '/explore', query: { entityId: 'anatomy.left_coronary' } } },
    { label: '在 3D 模型中定位', to: { path: '/explore', query: { entityId: 'anatomy.left_coronary' } } },
    { label: '在当前 3D 心脏模型中查看全心血流路径', to: { path: '/explore', query: { mode: 'reference', demo: 'heart_flow' } } },
  ])
})

test('a mechanism link opens the HRA 3D whole-heart flow path when its scene is allowed', () => {
  const [link] = createVisualActionLinks([
    { type: 'show_diagram', targetId: 'mechanism.stenosis', sceneId: 'scene.stenosis' },
  ], {
    entityIds: new Set(['mechanism.stenosis']),
    meshEntityIds: new Set(),
    sceneIds: new Set(['scene.stenosis']),
  })

  assert.deepEqual(link.to, { path: '/explore', query: { mode: 'reference', demo: 'heart_flow' } })
})

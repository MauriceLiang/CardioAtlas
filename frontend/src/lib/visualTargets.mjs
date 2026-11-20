const meshActionTypes = new Set(['focus_mesh', 'highlight_mesh'])
const mechanismActionTypes = new Set(['open_mechanism', 'show_diagram'])

export function createMeshEntityIds(mappings) {
  return new Set((Array.isArray(mappings) ? mappings : [])
    .filter((mapping) => mapping
      && mapping.renderMode === 'mesh'
      && Array.isArray(mapping.meshNames)
      && mapping.meshNames.length > 0
      && typeof mapping.entityId === 'string'
      && mapping.entityId.length > 0)
    .map((mapping) => mapping.entityId))
}

export function createVisualActionLinks(actions, allowed) {
  const links = []
  for (const action of Array.isArray(actions) ? actions : []) {
    if (!action || !allowed.entityIds.has(action.targetId)) continue

    if (meshActionTypes.has(action.type) && allowed.meshEntityIds.has(action.targetId)) {
      links.push({
        label: '在 3D 模型中定位',
        to: { path: '/explore', query: { entityId: action.targetId } },
      })
      continue
    }

    if (mechanismActionTypes.has(action.type)
      && typeof action.sceneId === 'string'
      && allowed.sceneIds.has(action.sceneId)) {
      links.push({
        label: '查看关联原理示意',
        to: {
          path: '/explore',
          query: {
            mode: 'previous',
            demo: 'coronary_stenosis',
            sceneId: action.sceneId,
            step: action.parameters?.step || '',
          },
        },
      })
    }
  }
  return links
}

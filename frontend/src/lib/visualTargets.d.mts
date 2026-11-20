export type VisualTargetAction = {
  type: string
  targetId: string
  sceneId?: string
  parameters?: Record<string, string>
}

export type VisualActionLink =
  | { label: string; to: { path: '/explore'; query: { entityId: string } } }
  | { label: string; to: { path: '/explore'; query: { mode: 'previous'; demo: 'coronary_stenosis'; sceneId: string; step: string } } }

export function createMeshEntityIds(
  mappings: readonly { entityId: string; renderMode: 'mesh' | 'diagram' | 'none'; meshNames: readonly string[] }[],
): Set<string>

export function createVisualActionLinks(
  actions: readonly VisualTargetAction[],
  allowed: { entityIds: ReadonlySet<string>; meshEntityIds: ReadonlySet<string>; sceneIds: ReadonlySet<string> },
): VisualActionLink[]

export type EntityKind = 'anatomy' | 'condition' | 'mechanism' | 'symptom' | 'risk_factor' | 'treatment'

export interface Entity {
  id: string
  kind: EntityKind
  zhName: string
  enName?: string
  summary?: string
  sourceIds: string[]
  renderMode: 'mesh' | 'diagram' | 'none'
  visualSceneId?: string
  reviewStatus: 'approved' | 'draft'
  revision?: string
  aliases?: string[]
}

export interface CourseEducationSection {
  heading: string
  paragraphs: string[]
}

export interface CourseEducation {
  revision: string
  checkedAt: string
  sourceIds: string[]
  sections: CourseEducationSection[]
}

export interface Source {
  id: string
  title: string
  url: string
  licenseNote: string
  checkedAt?: string
}

export interface GraphNode {
  id: string
  kind: EntityKind
  label: string
  renderMode?: 'mesh' | 'diagram' | 'none'
}

export interface GraphEdge {
  id: string
  fromId: string
  toId: string
  type: string
  statementId: string
  sourceIds: string[]
}

export interface GraphView {
  nodes: GraphNode[]
  edges: GraphEdge[]
  sources: Source[]
  graphVersion: string
}

export interface GraphPath {
  nodes: GraphNode[]
  edges: GraphEdge[]
  found: boolean
}

export interface SymptomAssociations {
  symptom: Entity
  graph: GraphView
  explanations: string[]
  nonDiagnostic: true
}

export interface VisualManifest {
  assetVersion: string
  meshMappings: { entityId: string; meshNames: string[]; renderMode: 'mesh' | 'diagram' | 'none' }[]
  sceneIds: string[]
  license: string
}

export interface MeshEducation {
  sourceConceptId: string
  title: string
  textZh: string
  sourceIds: string[]
  sources: Source[]
  disclaimer: string
}

export interface GraphStats {
  entityCount: number
  relationCount: number
  sourceCount: number
  graphVersion: string
}

export interface SymptomList {
  items: Entity[]
  safetyNotice: string
}

export interface MechanismList {
  items: Entity[]
}

export interface PresentationTopicSummary {
  id: string
  title: string
  revision: string
  purpose?: string
}

export interface PresentationTopicList {
  items: PresentationTopicSummary[]
}

export interface PresentationTopic {
  id: string
  revision: string
  title: string
  audience: 'patient' | 'professional'
  steps: { id: string; factIds: string[]; text: string; sourceIds: string[]; visualAction: { type: string; targetId: string; sceneId?: string; parameters?: Record<string, string> } }[]
  teachBackQuestions: string[]
  sourceIds: string[]
  disclaimer: string
}

export interface Handout {
  title: string
  summary: string
  sections: { heading: string; body: string }[]
  sources: Source[]
  revision: string
  disclaimer: string
}

export interface Scene {
  sceneId: string
  kind: string
  disclaimer: string
  steps: { stepId: string; label: string; visualAction: { type: string; targetId: string; sceneId?: string; parameters?: Record<string, string> }; sourceIds: string[] }[]
}

export interface Mechanism {
  entity: Entity
  scene: Scene
  steps: Scene['steps']
  sourceIds: string[]
  limitations: string[]
}

export interface ExplainResult {
  status: 'ok' | 'degraded' | 'blocked' | 'insufficient_evidence'
  answerMode: 'model' | 'excerpt' | 'blocked' | 'none' | 'clarification'
  answer: string
  citations: { sourceId: string; chunkId: string; statementIds: string[]; url?: string }[]
  evidence: RetrievalEvidence[]
  queryMode: 'hybrid' | 'lexical_only' | 'vector_only' | 'unavailable'
  indexVersion: string
  visualActions: { type: string; targetId: string; sceneId?: string; parameters?: Record<string, string> }[]
  relatedEntityIds: string[]
  safetyNotice: string
  subgraph?: GraphView | null
}

export interface RetrievalEvidence {
  chunkId: string
  sourceId: string
  sourceTitle?: string
  sourceCheckedAt?: string
  sourceRevision?: string
  sourceLicenseNote?: string
  statementIds: string[]
  entityIds: string[]
  title?: string
  url: string
  passage: string
  score: number
  matchedModes: ('lexical' | 'vector' | 'graph')[]
}

export interface RetrievalResult {
  items: RetrievalEvidence[]
  queryMode: 'hybrid' | 'lexical_only' | 'vector_only' | 'unavailable'
  indexVersion: string
}

export interface Envelope<T> {
  data: T
  meta: { request_id: string; schema_version: string }
}

async function get<T>(path: string, signal?: AbortSignal): Promise<Envelope<T>> {
  const response = await fetch(`/api/v1${path}`, { signal })
  const body = await response.json()
  if (!response.ok) {
    throw new Error(body?.error?.message || '知识服务暂不可用')
  }
  return body as Envelope<T>
}

export function listEntities(options: {
  q?: string
  kind?: EntityKind | ''
  page?: number
  size?: number
}, signal?: AbortSignal) {
  const params = new URLSearchParams()
  if (options.q) params.set('q', options.q)
  if (options.kind) params.set('kind', options.kind)
  if (options.page) params.set('page', String(options.page))
  if (options.size) params.set('size', String(options.size))
  return get<{ items: Entity[]; total: number; page: number }>(`/catalog/entities?${params}`, signal)
}

export function getEntity(id: string, signal?: AbortSignal) {
  return get<{ entity: Entity; sourceIds: string[]; visual: Record<string, unknown>; courseEducation?: CourseEducation | null }>(
    `/catalog/entities/${encodeURIComponent(id)}`,
    signal,
  )
}

export function listSources(q?: string, signal?: AbortSignal) {
  const params = new URLSearchParams()
  if (q) params.set('q', q)
  return get<{ items: Source[] }>(`/catalog/sources?${params}`, signal)
}

export function getSource(id: string, signal?: AbortSignal) {
  return get<Source>(`/catalog/sources/${encodeURIComponent(id)}`, signal)
}

export function getNeighborhood(id: string, depth = 2, signal?: AbortSignal) {
  const params = new URLSearchParams({ entity_id: id, depth: String(depth) })
  return get<GraphView>(`/graph/neighborhood?${params}`, signal)
}

export function getGraphPath(fromId: string, toId: string, maxDepth = 3, signal?: AbortSignal) {
  const params = new URLSearchParams({ from_id: fromId, to_id: toId, max_depth: String(maxDepth) })
  return get<GraphPath>(`/graph/path?${params}`, signal)
}

export function getGraphStats(signal?: AbortSignal) {
  return get<GraphStats>('/graph/stats', signal)
}

export function getSymptomAssociations(id: string, depth = 2, signal?: AbortSignal) {
  const params = new URLSearchParams({ depth: String(depth) })
  return get<SymptomAssociations>(`/symptoms/${encodeURIComponent(id)}/associations?${params}`, signal)
}

export function getVisualManifest(signal?: AbortSignal) {
  return get<VisualManifest>('/visual/manifest', signal)
}

export function getMeshEducation(sourceConceptId: string, signal?: AbortSignal) {
  const params = new URLSearchParams({ source_concept_id: sourceConceptId })
  return get<MeshEducation>(`/visual/mesh-education?${params}`, signal)
}

export function listSymptoms(signal?: AbortSignal) {
  return get<SymptomList>('/symptoms', signal)
}

export function listMechanisms(signal?: AbortSignal) {
  return get<MechanismList>('/mechanisms', signal)
}

export function listPresentationTopics(signal?: AbortSignal) {
  return get<PresentationTopicList>('/present/topics', signal)
}

export function getPresentationTopic(id: string, audience: 'patient' | 'professional', signal?: AbortSignal) {
  return get<PresentationTopic>(`/present/topics/${encodeURIComponent(id)}?audience=${audience}`, signal)
}

export function getHandout(id: string, audience: 'patient' | 'professional', signal?: AbortSignal) {
  return get<Handout>(`/present/topics/${encodeURIComponent(id)}/handout?audience=${audience}`, signal)
}

export function getVisualScene(id: string, signal?: AbortSignal) {
  return get<Scene>(`/visual/scenes/${encodeURIComponent(id)}`, signal)
}

export function getMechanism(id: string, signal?: AbortSignal) {
  return get<Mechanism>(`/mechanisms/${encodeURIComponent(id)}`, signal)
}

export function explainQuestion(
  payload: { question: string; audience?: 'student' | 'professional' | 'patient' },
  signal?: AbortSignal,
) {
  return fetch('/api/v1/assistant/explain', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal,
  }).then(async (response) => {
    const body = await response.json()
    if (!response.ok) throw new Error(body?.error?.message || '知识服务暂不可用')
    return body as Envelope<ExplainResult>
  })
}

export function searchEvidence(
  payload: { query: string; entityIds?: string[]; topK?: number },
  signal?: AbortSignal,
) {
  return fetch('/api/v1/retrieval/search', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal,
  }).then(async (response) => {
    const body = await response.json()
    if (!response.ok) throw new Error(body?.error?.message || '资料检索暂不可用')
    return body as Envelope<RetrievalResult>
  })
}

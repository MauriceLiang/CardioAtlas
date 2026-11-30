<script setup lang="ts">
import cytoscape from 'cytoscape'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import SourceList from '../components/SourceList.vue'
import { getEntity, getGraphPath, getGraphStats, getNeighborhood, getVisualManifest, listEntities } from '../api/graph'
import type { Entity, GraphEdge, GraphNode, GraphStats, GraphView as GraphViewData } from '../api/graph'
import { createMeshEntityIds } from '../lib/visualTargets.mjs'

const route = useRoute()
const router = useRouter()
const defaultGraphEntityId = 'condition.coronary_heart_disease'
const startId = ref(typeof route.query.entityId === 'string' ? route.query.entityId : '')
const targetId = ref('')
const entitySearch = ref('')
const entityOptions = ref<Entity[]>([])
const meshEntityIds = ref(new Set<string>())
const graph = ref<GraphViewData | null>(null)
const pathNodes = ref<GraphNode[]>([])
const pathEdges = ref<GraphEdge[]>([])
const stats = ref<GraphStats | null>(null)
const loading = ref(false)
const error = ref('')
const selectedEdge = ref<GraphEdge | null>(null)
const selectedNode = ref<GraphNode | null>(null)
const selectedEntity = ref<Entity | null>(null)
const nodeLoading = ref(false)
const nodeError = ref('')
const cyHost = ref<HTMLDivElement | null>(null)
const lifecycleController = new AbortController()
const queryMode = ref<'neighborhood' | 'path' | null>(null)
let queryController: AbortController | null = null
let detailController: AbortController | null = null
let cy: cytoscape.Core | null = null

const filteredEntityOptions = computed(() => {
  const query = entitySearch.value.trim().toLocaleLowerCase()
  if (!query) return entityOptions.value
  return entityOptions.value.filter((entity) => `${entity.zhName} ${entity.enName || ''} ${entity.id}`.toLocaleLowerCase().includes(query))
})
const visibleNodes = computed(() => graph.value?.nodes ?? pathNodes.value)
const visibleEdges = computed(() => graph.value?.edges ?? pathEdges.value)
const selectedNodeEdges = computed(() => {
  const selectedId = selectedNode.value?.id
  return selectedId
    ? visibleEdges.value.filter((edge) => edge.fromId === selectedId || edge.toId === selectedId)
    : []
})

const nodeLabel: Record<GraphNode['kind'], string> = {
  anatomy: '解剖',
  condition: '疾病主题',
  mechanism: '机制',
  symptom: '表现',
}
const relationLabels: Record<string, string> = {
  PART_OF: '属于',
  SUPPLIES: '供血至',
  MAY_CONTRIBUTE_TO: '可能促成',
  MAY_PRESENT_WITH: '可能伴随',
  ILLUSTRATED_BY: '示意图',
  SUPPORTED_BY: '来源支持',
  ABOUT: '关于',
}

function relationLabel(type: string) {
  return relationLabels[type] || type
}

function filterEntityOptions(query: string) {
  entitySearch.value = query
}

function resetEntitySearch() {
  entitySearch.value = ''
}

function graphNodeLabel(id: string) {
  return visibleNodes.value.find((node) => node.id === id)?.label || id
}

async function loadStats(): Promise<boolean> {
  try {
    stats.value = (await getGraphStats(lifecycleController.signal)).data
    return true
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
      error.value = cause instanceof Error ? cause.message : '图谱统计暂不可用'
    }
    return false
  }
}

async function loadEntityOptions(): Promise<boolean> {
  const [entities, visual] = await Promise.allSettled([
    listEntities({ page: 1, size: 100 }, lifecycleController.signal),
    getVisualManifest(lifecycleController.signal),
  ])
  if (entities.status === 'fulfilled') entityOptions.value = entities.value.data.items
  else if (!(entities.reason instanceof DOMException && entities.reason.name === 'AbortError')) {
    error.value = '实体列表暂不可用。'
  }
  if (visual.status === 'fulfilled') {
    meshEntityIds.value = createMeshEntityIds(visual.value.data.meshMappings)
  }
  return entities.status === 'fulfilled'
}

async function initializeGraph() {
  error.value = ''
  const [statsReady, entitiesReady] = await Promise.all([loadStats(), loadEntityOptions()])
  if (!startId.value && statsReady && entitiesReady && entityOptions.value.some((entity) => entity.id === defaultGraphEntityId)) {
    startId.value = defaultGraphEntityId
  }
  if (startId.value && queryMode.value === null) void loadNeighborhood()
}

function retry() {
  error.value = ''
  if (queryMode.value === 'path') {
    void findPath()
    return
  }
  if (queryMode.value === 'neighborhood' || startId.value.trim()) {
    void loadNeighborhood()
    return
  }
  void initializeGraph()
}

function beginQuery() {
  queryController?.abort()
  queryController = new AbortController()
  return queryController
}

async function loadNeighborhood() {
  const entityId = startId.value.trim()
  if (!entityId) {
    error.value = '请输入图谱实体 ID。请勿输入个人健康信息。'
    return
  }
  queryMode.value = 'neighborhood'
  loading.value = true
  error.value = ''
  graph.value = null
  pathNodes.value = []
  pathEdges.value = []
  selectedEdge.value = null
  selectedNode.value = null
  selectedEntity.value = null
  const query = entityId ? { entityId } : {}
  if (route.query.entityId !== entityId) await router.replace({ path: '/graph', query })
  const controller = beginQuery()
  try {
    graph.value = (await getNeighborhood(entityId, 2, controller.signal)).data
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
      error.value = cause instanceof Error ? cause.message : '图谱邻域暂不可用'
    }
  } finally {
    loading.value = false
  }
}

async function findPath() {
  const fromId = startId.value.trim()
  const toId = targetId.value.trim()
  if (!fromId || !toId) {
    error.value = '请输入起点和终点实体 ID。请勿输入个人健康信息。'
    return
  }
  queryMode.value = 'path'
  loading.value = true
  error.value = ''
  graph.value = null
  selectedEdge.value = null
  selectedNode.value = null
  selectedEntity.value = null
  const controller = beginQuery()
  try {
    const data = (await getGraphPath(fromId, toId, 3, controller.signal)).data
    pathNodes.value = data.nodes
    pathEdges.value = data.edges
    if (!data.found) error.value = '没有找到带有来源链的有向关系路径。'
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
      error.value = cause instanceof Error ? cause.message : '关系路径暂不可用'
    }
  } finally {
    loading.value = false
  }
}

async function loadNodeDetails(node: GraphNode) {
  detailController?.abort()
  const controller = new AbortController()
  detailController = controller
  selectedNode.value = node
  selectedEdge.value = null
  selectedEntity.value = null
  nodeError.value = ''
  nodeLoading.value = true
  try {
    selectedEntity.value = (await getEntity(node.id, controller.signal)).data.entity
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') return
    nodeError.value = cause instanceof Error ? cause.message : '实体详情暂不可用'
  } finally {
    if (detailController === controller) nodeLoading.value = false
  }
}

function renderGraph() {
  if (!cy) return
  const nodes = graph.value?.nodes ?? pathNodes.value
  const edges = graph.value?.edges ?? pathEdges.value
  const elements: cytoscape.ElementDefinition[] = [
    ...nodes.map((node) => ({ data: { id: node.id, label: node.label, kind: nodeLabel[node.kind] } })),
    ...edges.map((edge) => ({
      data: { id: edge.id, source: edge.fromId, target: edge.toId, label: relationLabel(edge.type), relation: edge },
    })),
  ]
  cy.elements().remove()
  if (!elements.length) return
  cy.resize()
  cy.add(elements)
  cy.layout({ name: 'breadthfirst', directed: true, fit: true, padding: 56, spacingFactor: 1.08, nodeDimensionsIncludeLabels: true }).run()
  cy.fit(cy.elements(), 56)
}

function selectEdge(edge: GraphEdge) {
  selectedEdge.value = edge
  selectedNode.value = null
  selectedEntity.value = null
}

function graphColor(name: string) {
  return cyHost.value ? getComputedStyle(cyHost.value).getPropertyValue(name).trim() : ''
}

onMounted(() => {
  if (!cyHost.value) return
  const palette = {
    text: graphColor('--ca-ink'),
    node: graphColor('--ca-surface'),
    border: graphColor('--ca-line-strong'),
    edge: graphColor('--ca-graph-edge'),
    canvas: graphColor('--ca-bg-2'),
    accent: graphColor('--ca-accent'),
  }
  cy = cytoscape({
    container: cyHost.value,
    elements: [],
    minZoom: 0.35,
    maxZoom: 2.2,
    style: [
      { selector: 'node', style: { label: 'data(label)', 'text-wrap': 'wrap', 'text-max-width': '152px', 'font-size': '14px', color: palette.text, 'text-valign': 'center', 'text-halign': 'center', width: '168px', height: '64px', shape: 'round-rectangle', 'background-color': palette.node, 'border-width': '1px', 'border-color': palette.border } },
      { selector: 'edge', style: { label: '', width: '1.5px', 'line-color': palette.edge, 'target-arrow-color': palette.edge, 'target-arrow-shape': 'triangle', 'curve-style': 'bezier' } },
      { selector: 'edge:selected', style: { label: 'data(label)', 'font-size': '13px', color: palette.text, 'text-background-color': palette.canvas, 'text-background-opacity': 1, 'text-background-padding': '5px' } },
      { selector: ':selected', style: { 'border-width': '3px', 'border-color': palette.accent, 'line-color': palette.accent, 'target-arrow-color': palette.accent } },
    ],
    layout: { name: 'breadthfirst', directed: true, fit: true, padding: 56, spacingFactor: 1.08, nodeDimensionsIncludeLabels: true },
  })
  cy.on('tap', 'edge', (event) => {
    selectedEdge.value = event.target.data('relation') as GraphEdge
    selectedNode.value = null
    selectedEntity.value = null
  })
  cy.on('tap', 'node', (event) => {
    const id = event.target.id()
    const node = [...(graph.value?.nodes ?? pathNodes.value)].find((item) => item.id === id)
    if (node) void loadNodeDetails(node)
  })
  if (startId.value) {
    void loadStats()
    void loadEntityOptions()
    void loadNeighborhood()
  } else {
    void initializeGraph()
  }
})

watch([graph, pathNodes, pathEdges], renderGraph, { deep: true, flush: 'post' })
watch(() => route.query.entityId, (value) => {
  const nextId = typeof value === 'string' ? value : ''
  if (nextId !== startId.value) {
    startId.value = nextId
    if (nextId) {
      void loadNeighborhood()
    } else {
      graph.value = null
      pathNodes.value = []
      pathEdges.value = []
      error.value = ''
    }
  }
})
onBeforeUnmount(() => {
  lifecycleController.abort()
  queryController?.abort()
  detailController?.abort()
  cy?.destroy()
  cy = null
})
</script>

<template>
  <section class="graph-view">
    <aside class="graph-filter-rail" aria-label="图谱查询条件">
      <header class="graph-rail-heading">
        <h1>知识图谱</h1>
        <p>查看当前模式允许查询的结构与来源关系。</p>
      </header>

      <section class="graph-search-panel" aria-label="关系查询">
        <div class="graph-query-block">
          <div class="graph-query-heading">
            <h2 class="graph-section-label">查询邻域</h2>
            <span>2 跳</span>
          </div>
          <div class="graph-input-group graph-input-stacked">
            <label>
              <span>中心实体</span>
              <el-select
                v-model="startId"
                class="graph-entity-select"
                aria-label="中心实体"
                placeholder="搜索知识实体"
                filterable
                clearable
                :filter-method="filterEntityOptions"
                popper-class="graph-select-popper"
                @change="resetEntitySearch"
              >
                <el-option v-for="entity in filteredEntityOptions" :key="entity.id" :value="entity.id" :label="entity.zhName" :title="`${entity.enName || entity.zhName} · ${entity.id}`" />
              </el-select>
            </label>
            <button class="primary-button" type="button" :disabled="loading" @click="loadNeighborhood">{{ loading ? '查询中…' : '查看 2 跳邻域' }}</button>
          </div>
        </div>

        <div class="graph-query-block graph-path-query">
          <div class="graph-query-heading">
            <h2 class="graph-section-label">有向路径</h2>
            <span>最多 3 跳</span>
          </div>
          <p class="graph-path-context">起点使用当前中心实体</p>
          <div class="graph-input-group graph-input-stacked">
            <label>
              <span>终点实体</span>
              <el-select
                v-model="targetId"
                class="graph-entity-select"
                aria-label="终点实体"
                placeholder="搜索终点实体"
                filterable
                clearable
                :filter-method="filterEntityOptions"
                popper-class="graph-select-popper"
                @change="resetEntitySearch"
              >
                <el-option v-for="entity in filteredEntityOptions" :key="entity.id" :value="entity.id" :label="entity.zhName" :title="`${entity.enName || entity.zhName} · ${entity.id}`" />
              </el-select>
            </label>
            <button class="secondary-button" type="button" :disabled="loading" @click="findPath">查找关系路径</button>
          </div>
        </div>

        <p class="field-note">仅可选择当前模式提供的知识实体。请勿输入个人健康描述、病历或正在发生的症状。</p>
      </section>

      <section class="graph-rail-stats" aria-label="知识图谱统计">
        <p class="graph-section-label">当前数据</p>
        <div class="graph-stat-grid">
          <div><strong>{{ stats?.entityCount ?? '—' }}</strong><span>实体</span></div>
          <div><strong>{{ stats?.relationCount ?? '—' }}</strong><span>关系</span></div>
          <div><strong>{{ stats?.sourceCount ?? '—' }}</strong><span>来源</span></div>
        </div>
      </section>

      <p v-if="error" class="inline-error graph-error" role="alert">
        {{ error }} <button class="text-action" type="button" @click="retry">重试</button>
      </p>
      <p class="graph-rail-note">箭头表示来源中的关系方向，不代表诊断或必然因果。</p>
    </aside>

    <main class="graph-network-panel" aria-label="知识关系网络">
      <header class="graph-network-heading">
        <div>
          <strong>{{ queryMode === 'path' ? '有向关系路径' : graph?.nodes.length ? `${graphNodeLabel(startId)}关系网络` : '关系网络' }}</strong>
          <span>{{ loading ? '正在查询…' : graph?.graphVersion ? `数据版本 ${graph.graphVersion}` : '仅显示当前模式可查询的关系' }}</span>
        </div>
        <div v-if="graph || pathNodes.length" class="graph-result-counts">
          <span><strong>{{ graph?.nodes.length ?? pathNodes.length }}</strong> 个节点</span>
          <span><strong>{{ graph?.edges.length ?? pathEdges.length }}</strong> 条关系</span>
        </div>
      </header>

      <section class="graph-workspace" aria-label="知识关系可视化">
        <div class="cytoscape-canvas" ref="cyHost" data-testid="graph-canvas"></div>
        <div v-if="(graph?.nodes.length ?? pathNodes.length) === 0" class="graph-empty" data-testid="graph-empty">
          <strong>{{ loading ? '正在读取图谱关系…' : queryMode ? '当前查询没有可展示的关系' : '选择中心实体查看关系' }}</strong>
          <p v-if="stats">当前可查询数据包含 {{ stats.entityCount }} 个实体、{{ stats.relationCount }} 条关系。</p>
          <p v-else>正在读取实际图谱统计；连接失败时不会回退到预绘制的示例数据。</p>
        </div>
      </section>
      <details v-if="visibleNodes.length || visibleEdges.length" class="graph-accessible-index">
        <summary>用列表浏览节点与关系 <span>{{ visibleNodes.length }} 个节点 · {{ visibleEdges.length }} 条关系</span></summary>
        <nav class="graph-accessible-list" aria-label="键盘可操作的图谱内容">
          <div v-if="visibleNodes.length" class="graph-accessible-group">
            <span>节点</span>
            <button v-for="node in visibleNodes" :key="node.id" type="button" @click="loadNodeDetails(node)">{{ node.label }}</button>
          </div>
          <div v-if="visibleEdges.length" class="graph-accessible-group">
            <span>关系</span>
            <button
              v-for="edge in visibleEdges"
              :key="edge.id"
              type="button"
              :title="`${edge.fromId} → ${edge.toId}`"
              :aria-label="`${relationLabel(edge.type)}：${graphNodeLabel(edge.fromId)}到${graphNodeLabel(edge.toId)}，${edge.fromId}到${edge.toId}`"
              @click="selectEdge(edge)"
            >{{ relationLabel(edge.type) }} · {{ graphNodeLabel(edge.fromId) }} → {{ graphNodeLabel(edge.toId) }}</button>
          </div>
        </nav>
      </details>
      <footer class="graph-network-footer">
        <span>关系依据来源引用链绘制</span>
        <span>拖动画布以调整视图</span>
      </footer>
    </main>

    <aside class="graph-relation-rail" :class="{ 'is-detail-selected': selectedNode || selectedEdge }" aria-label="关系详情与来源">
      <header class="graph-rail-heading relation-rail-heading">
        <h2>{{ selectedNode ? '实体详情' : '关系详情' }}</h2>
      </header>
      <template v-if="selectedNode">
        <div v-if="nodeLoading" class="graph-relation-empty" role="status">正在读取实体详情…</div>
        <p v-else-if="nodeError" class="inline-error" role="alert">
          {{ nodeError }} <button class="text-action" type="button" @click="loadNodeDetails(selectedNode!)">重试</button>
        </p>
        <template v-else-if="selectedEntity">
          <div class="graph-selected-relation">
            <span class="relation-kind">{{ nodeLabel[selectedEntity.kind] }}</span>
            <strong>{{ selectedEntity.zhName }}</strong>
            <small v-if="selectedEntity.enName" class="graph-entity-en-name">{{ selectedEntity.enName }}</small>
            <small class="graph-entity-id">{{ selectedEntity.id }}</small>
          </div>
          <p class="graph-node-summary">{{ selectedEntity.summary }}</p>
          <section class="graph-node-relations" aria-label="当前图谱中的直接关系">
            <header class="graph-node-section-heading">
              <h3>直接关系</h3>
              <span>{{ selectedNodeEdges.length }} 条</span>
            </header>
            <button
              v-for="edge in selectedNodeEdges"
              :key="edge.id"
              class="graph-node-relation"
              type="button"
              :aria-label="`${relationLabel(edge.type)}：${graphNodeLabel(edge.fromId)}到${graphNodeLabel(edge.toId)}，查看来源`"
              @click="selectEdge(edge)"
            >
              <span class="graph-node-relation-kind">{{ relationLabel(edge.type) }}</span>
              <span class="graph-node-relation-flow">
                {{ graphNodeLabel(edge.fromId) }} <span aria-hidden="true">→</span> {{ graphNodeLabel(edge.toId) }}
              </span>
            </button>
            <p v-if="!selectedNodeEdges.length" class="graph-node-relations-empty">当前查询结果中没有与此实体直接相连的关系。</p>
          </section>
          <div class="detail-links">
            <RouterLink :to="{ path: '/atlas', query: { entityId: selectedEntity.id } }">打开百科详情</RouterLink>
            <RouterLink v-if="meshEntityIds.has(selectedEntity.id)" :to="{ path: '/explore', query: { entityId: selectedEntity.id } }">在 3D 中定位</RouterLink>
            <span v-else class="not-modeled-note">参考模型没有此实体的独立网格映射</span>
          </div>
          <SourceList :source-ids="selectedEntity.sourceIds" label="查看该实体的来源" />
        </template>
      </template>
      <template v-else-if="selectedEdge">
        <div class="graph-selected-relation">
          <span class="relation-kind">{{ relationLabel(selectedEdge.type) }}</span>
          <strong>{{ graphNodeLabel(selectedEdge.fromId) }}</strong>
          <small>{{ selectedEdge.fromId }} · {{ selectedEdge.type }}</small>
          <span class="relation-arrow" aria-hidden="true">↓</span>
          <strong>{{ graphNodeLabel(selectedEdge.toId) }}</strong>
          <small>{{ selectedEdge.toId }}</small>
        </div>
        <dl class="graph-relation-meta">
          <div><dt>陈述 ID</dt><dd>{{ selectedEdge.statementId }}</dd></div>
          <div><dt>来源</dt><dd>{{ selectedEdge.sourceIds.join('、') }}</dd></div>
        </dl>
        <SourceList :source-ids="selectedEdge.sourceIds" label="查看关系来源" />
        <p class="graph-relation-note">关系方向和语义可通过来源条目追踪；结构相邻不表示血液会直接流过。</p>
      </template>
      <div v-else class="graph-relation-empty">
        <strong>从关系开始阅读</strong>
        <p>点击画布中的连线，可查看关系方向、陈述 ID 与可追溯来源。</p>
        <ol class="graph-detail-steps" aria-label="查看关系步骤">
          <li><span>01</span>选中一条关系</li>
          <li><span>02</span>核对来源引用</li>
        </ol>
      </div>
      <div class="graph-relation-legend">
        <p class="graph-section-label">阅读图谱</p>
        <div><i class="legend-node" aria-hidden="true"></i><span>实体节点</span></div>
        <div><i class="legend-edge" aria-hidden="true"></i><span>有来源关系</span></div>
        <small>画布仅绘制服务返回的实体和关系。</small>
      </div>
    </aside>
  </section>
</template>

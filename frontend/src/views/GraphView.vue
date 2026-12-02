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
const startSearch = ref('')
const targetSearch = ref('')
const activeQuery = ref<'neighborhood' | 'path'>('neighborhood')
const layoutMode = ref<'cose' | 'concentric' | 'breadthfirst'>('cose')
const zoomLevel = ref(1)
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
let resizeObserver: ResizeObserver | null = null
let resizeTimer: number | undefined

function filterEntities(query: string) {
  const normalized = query.trim().toLocaleLowerCase()
  if (!normalized) return entityOptions.value
  return entityOptions.value.filter((entity) => `${entity.zhName} ${entity.enName || ''} ${entity.id}`.toLocaleLowerCase().includes(normalized))
}
const filteredStartOptions = computed(() => filterEntities(startSearch.value))
const filteredTargetOptions = computed(() => filterEntities(targetSearch.value))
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
  risk_factor: '危险因素',
  treatment: '治疗方式',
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

const kindOrder: GraphNode['kind'][] = ['condition', 'mechanism', 'symptom', 'risk_factor', 'treatment', 'anatomy']

const kindCounts = computed(() => {
  const counts = new Map<GraphNode['kind'], number>()
  for (const node of visibleNodes.value) counts.set(node.kind, (counts.get(node.kind) || 0) + 1)
  return [...counts.entries()]
    .sort((a, b) => kindOrder.indexOf(a[0]) - kindOrder.indexOf(b[0]))
    .map(([kind, count]) => ({ kind, label: nodeLabel[kind], count }))
})

const relationCounts = computed(() => {
  const counts = new Map<string, number>()
  for (const edge of visibleEdges.value) counts.set(edge.type, (counts.get(edge.type) || 0) + 1)
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([type, count]) => ({ type, label: relationLabel(type), count }))
})

function entityName(id: string) {
  return entityOptions.value.find((entity) => entity.id === id)?.zhName || id
}

function filterStartOptions(query: string) {
  startSearch.value = query
}

function resetStartSearch() {
  startSearch.value = ''
}

function filterTargetOptions(query: string) {
  targetSearch.value = query
}

function resetTargetSearch() {
  targetSearch.value = ''
}

function handleStartVisible(visible: boolean) {
  if (!visible) resetStartSearch()
}

function handleTargetVisible(visible: boolean) {
  if (!visible) resetTargetSearch()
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
  activeQuery.value = 'neighborhood'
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
  activeQuery.value = 'path'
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
  focusNode(node.id)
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
    ...nodes.map((node) => ({ data: { id: node.id, label: node.label, kind: node.kind, kindLabel: nodeLabel[node.kind] } })),
    ...edges.map((edge) => ({
      data: { id: edge.id, source: edge.fromId, target: edge.toId, label: relationLabel(edge.type), relation: edge },
    })),
  ]
  cy.elements().remove()
  if (!elements.length) {
    syncZoom()
    return
  }
  cy.add(elements)
  applyLayout()
}

function layoutOptions(): cytoscape.LayoutOptions {
  const padding = cy && cy.width() < 640 ? 28 : 48
  if (layoutMode.value === 'concentric') {
    return {
      name: 'concentric',
      fit: true,
      padding,
      minNodeSpacing: 44,
      levelWidth: () => 2,
      concentric: (node: cytoscape.NodeSingular) => node.degree(false),
      avoidOverlap: true,
      nodeDimensionsIncludeLabels: true,
      animate: false,
    }
  }
  if (layoutMode.value === 'breadthfirst') {
    return {
      name: 'breadthfirst',
      directed: true,
      fit: true,
      padding,
      spacingFactor: 1.15,
      nodeDimensionsIncludeLabels: true,
      animate: false,
    }
  }
  return coseLayoutOptions()
}

function coseLayoutOptions(): cytoscape.LayoutOptions {
  const padding = cy && cy.width() < 640 ? 28 : 48
  return {
    name: 'cose',
    fit: true,
    padding,
    animate: false,
    randomize: false,
    nodeRepulsion: 12000,
    idealEdgeLength: 90,
    edgeElasticity: 100,
    gravity: 60,
    numIter: 800,
    nodeDimensionsIncludeLabels: true,
  }
}

function applyLayout() {
  if (!cy) return
  const elements = cy.elements()
  if (!elements.length) {
    syncZoom()
    return
  }
  cy.resize()
  syncNodeScale()
  const layout = cy.layout(layoutOptions())
  layout.on('layoutstop', () => {
    if (!cy) return
    cy.fit(elements, cy.width() < 640 ? 28 : 48)
    syncZoom()
  })
  layout.run()
}

function syncNodeScale() {
  if (!cy) return
  const narrow = cy.width() < 700
  cy.style().selector('node').style({
    width: narrow ? '132px' : '156px',
    height: narrow ? '50px' : '58px',
    'font-size': narrow ? '12px' : '13px',
    'text-max-width': narrow ? '116px' : '140px',
  }).update()
}

function focusInCanvas(collection: cytoscape.CollectionReturnValue) {
  if (!cy) return
  const related = collection.union(collection.connectedEdges()).union(collection.connectedEdges().connectedNodes())
  cy.elements().addClass('is-dimmed')
  related.removeClass('is-dimmed')
  related.select()
}

function focusView(collection: cytoscape.CollectionReturnValue) {
  if (!cy) return
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  cy.animate({ center: { eles: collection }, zoom: Math.max(cy.zoom(), 1.1) }, { duration: reduceMotion ? 0 : 180 })
}

function focusNode(nodeId: string) {
  if (!cy) return
  const node = cy.getElementById(nodeId)
  if (!node.length) return
  cy.elements().unselect()
  node.select()
  focusInCanvas(node)
  focusView(node)
}

function focusEdge(edgeId: string) {
  if (!cy) return
  const edge = cy.getElementById(edgeId)
  if (!edge.length) return
  cy.elements().unselect()
  edge.select()
  focusInCanvas(edge)
  focusView(edge)
}

function clearCanvasFocus() {
  if (!cy) return
  cy.elements().unselect()
  cy.elements().removeClass('is-dimmed')
}

function clearSelection() {
  detailController?.abort()
  selectedEdge.value = null
  selectedNode.value = null
  selectedEntity.value = null
  nodeError.value = ''
  nodeLoading.value = false
  clearCanvasFocus()
}

function syncZoom() {
  zoomLevel.value = cy ? cy.zoom() : 1
}

function zoomBy(factor: number) {
  if (!cy) return
  const level = Math.min(cy.maxZoom(), Math.max(cy.minZoom(), cy.zoom() * factor))
  cy.zoom({ level, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } })
  syncZoom()
}

function fitGraph() {
  if (!cy || !cy.elements().length) return
  cy.fit(cy.elements(), cy.width() < 640 ? 28 : 48)
  syncZoom()
}

function setLayout(mode: 'cose' | 'concentric' | 'breadthfirst') {
  layoutMode.value = mode
  applyLayout()
}

function selectEdge(edge: GraphEdge) {
  selectedEdge.value = edge
  selectedNode.value = null
  selectedEntity.value = null
  focusEdge(edge.id)
}

function graphColor(name: string) {
  return cyHost.value ? getComputedStyle(cyHost.value).getPropertyValue(name).trim() : ''
}

onMounted(() => {
  if (!cyHost.value) return
  const palette = {
    text: graphColor('--ca-ink'),
    node: graphColor('--ca-surface-2'),
    border: graphColor('--ca-line-strong'),
    edge: graphColor('--ca-graph-edge'),
    canvas: graphColor('--ca-bg-2'),
    accent: graphColor('--ca-accent'),
    condition: graphColor('--ca-graph-condition'),
    mechanism: graphColor('--ca-graph-mechanism'),
    symptom: graphColor('--ca-graph-symptom'),
    anatomy: graphColor('--ca-graph-anatomy'),
    risk: graphColor('--ca-graph-risk'),
    treatment: graphColor('--ca-graph-treatment'),
  }
  cy = cytoscape({
    container: cyHost.value,
    elements: [],
    minZoom: 0.15,
    maxZoom: 3,
    style: [
      { selector: 'node', style: { label: 'data(label)', 'text-wrap': 'wrap', 'text-max-width': '140px', 'font-size': '13px', 'line-height': 1.3, color: palette.text, 'text-valign': 'center', 'text-halign': 'center', width: '156px', height: '58px', shape: 'round-rectangle', 'background-color': palette.node, 'border-width': '1.5px', 'border-color': palette.border } },
      { selector: 'node[kind = "condition"]', style: { 'border-color': palette.condition } },
      { selector: 'node[kind = "mechanism"]', style: { 'border-color': palette.mechanism } },
      { selector: 'node[kind = "symptom"]', style: { 'border-color': palette.symptom } },
      { selector: 'node[kind = "anatomy"]', style: { 'border-color': palette.anatomy } },
      { selector: 'node[kind = "risk_factor"]', style: { 'border-color': palette.risk } },
      { selector: 'node[kind = "treatment"]', style: { 'border-color': palette.treatment } },
      { selector: 'edge', style: { width: '1.5px', 'line-color': palette.edge, 'target-arrow-color': palette.edge, 'target-arrow-shape': 'triangle', 'arrow-scale': 0.9, 'curve-style': 'bezier' } },
      { selector: 'edge.show-label', style: { label: 'data(label)', 'font-size': '12px', color: palette.text, 'text-background-color': palette.canvas, 'text-background-opacity': 1, 'text-background-padding': '4px', 'text-rotation': 'autorotate' } },
      { selector: 'edge:selected', style: { label: 'data(label)', 'font-size': '12px', color: palette.text, 'text-background-color': palette.canvas, 'text-background-opacity': 1, 'text-background-padding': '4px', 'text-rotation': 'autorotate' } },
      { selector: ':selected', style: { 'border-width': '3px', 'border-color': palette.accent, 'line-color': palette.accent, 'target-arrow-color': palette.accent } },
      { selector: '.is-dimmed', style: { opacity: 0.18 } },
      { selector: 'node.is-dimmed', style: { 'text-opacity': 0.2 } },
    ],
  })
  cy.on('tap', 'edge', (event) => {
    selectEdge(event.target.data('relation') as GraphEdge)
  })
  cy.on('tap', 'node', (event) => {
    const id = event.target.id()
    const node = [...(graph.value?.nodes ?? pathNodes.value)].find((item) => item.id === id)
    if (node) void loadNodeDetails(node)
  })
  cy.on('tap', (event) => {
    if (event.target === cy) clearSelection()
  })
  cy.on('mouseover', 'edge', (event) => {
    event.target.addClass('show-label')
  })
  cy.on('mouseout', 'edge', (event) => {
    event.target.removeClass('show-label')
  })
  cy.on('zoom', syncZoom)
  if (typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => {
      window.clearTimeout(resizeTimer)
      resizeTimer = window.setTimeout(() => {
        cy?.resize()
        applyLayout()
      }, 140)
    })
    resizeObserver.observe(cyHost.value)
  }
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
  window.clearTimeout(resizeTimer)
  resizeObserver?.disconnect()
  resizeObserver = null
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
        <div class="graph-query-mode" role="group" aria-label="查询方式">
          <button type="button" :aria-pressed="activeQuery === 'neighborhood'" :class="{ 'is-active': activeQuery === 'neighborhood' }" @click="activeQuery = 'neighborhood'">邻域</button>
          <button type="button" :aria-pressed="activeQuery === 'path'" :class="{ 'is-active': activeQuery === 'path' }" @click="activeQuery = 'path'">有向路径</button>
        </div>

        <div v-if="activeQuery === 'neighborhood'" class="graph-query-block" role="group" aria-label="查询邻域">
          <div class="graph-query-heading">
            <h2 class="graph-section-label">查询邻域</h2>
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
                :filter-method="filterStartOptions"
                popper-class="graph-select-popper"
                @change="resetStartSearch"
                @visible-change="handleStartVisible"
              >
                <el-option v-for="entity in filteredStartOptions" :key="entity.id" :value="entity.id" :label="entity.zhName" :title="`${entity.enName || entity.zhName} · ${entity.id}`" />
              </el-select>
            </label>
            <button class="primary-button" type="button" :disabled="loading" @click="loadNeighborhood">{{ loading ? '查询中…' : '查看 2 跳邻域' }}</button>
          </div>
        </div>

        <div v-else class="graph-query-block" role="group" aria-label="查询有向路径">
          <div class="graph-query-heading">
            <h2 class="graph-section-label">有向路径</h2>
            <span>最多 3 跳</span>
          </div>
          <p class="graph-path-context">起点：{{ startId ? entityName(startId) : '先选择中心实体' }}</p>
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
                :filter-method="filterTargetOptions"
                popper-class="graph-select-popper"
                @change="resetTargetSearch"
                @visible-change="handleTargetVisible"
              >
                <el-option v-for="entity in filteredTargetOptions" :key="entity.id" :value="entity.id" :label="entity.zhName" :title="`${entity.enName || entity.zhName} · ${entity.id}`" />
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
          <h2>{{ queryMode === 'path' ? '有向关系路径' : graph?.nodes.length ? `${graphNodeLabel(startId)}关系网络` : '关系网络' }}</h2>
          <span>{{ loading ? '正在查询…' : graph?.graphVersion ? `数据版本 ${graph.graphVersion}` : '仅显示当前模式可查询的关系' }}</span>
        </div>
        <div v-if="graph || pathNodes.length" class="graph-result-counts">
          <span><strong>{{ graph?.nodes.length ?? pathNodes.length }}</strong> 个节点</span>
          <span><strong>{{ graph?.edges.length ?? pathEdges.length }}</strong> 条关系</span>
        </div>
      </header>

      <section class="graph-workspace" aria-label="知识关系可视化">
        <div class="cytoscape-canvas" ref="cyHost" data-testid="graph-canvas"></div>
        <div v-if="visibleNodes.length" class="graph-canvas-toolbar" role="group" aria-label="画布视图控制">
          <div class="graph-layout-switch" role="group" aria-label="图谱布局">
            <button type="button" :aria-pressed="layoutMode === 'cose'" :class="{ 'is-active': layoutMode === 'cose' }" @click="setLayout('cose')">力导向</button>
            <button type="button" :aria-pressed="layoutMode === 'concentric'" :class="{ 'is-active': layoutMode === 'concentric' }" @click="setLayout('concentric')">环状</button>
            <button type="button" :aria-pressed="layoutMode === 'breadthfirst'" :class="{ 'is-active': layoutMode === 'breadthfirst' }" @click="setLayout('breadthfirst')">层次</button>
          </div>
          <span class="graph-toolbar-divider" aria-hidden="true"></span>
          <button type="button" class="graph-tool-button" aria-label="缩小" @click="zoomBy(0.8)">−</button>
          <span class="graph-zoom-value" aria-live="polite">{{ Math.round(zoomLevel * 100) }}%</span>
          <button type="button" class="graph-tool-button" aria-label="放大" @click="zoomBy(1.25)">+</button>
          <button type="button" class="graph-fit-button" @click="fitGraph">适配</button>
        </div>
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
        <span>滚轮缩放 · 拖动平移</span>
      </footer>
    </main>

    <aside class="graph-relation-rail" :class="{ 'is-detail-selected': selectedNode || selectedEdge }" aria-label="关系详情与来源">
      <header class="graph-rail-heading relation-rail-heading">
        <h2>{{ selectedNode ? '实体详情' : selectedEdge ? '关系详情' : '图谱概览' }}</h2>
        <button v-if="selectedNode || selectedEdge" class="text-action" type="button" @click="clearSelection">返回概览</button>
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
      <template v-else>
        <section class="graph-overview" aria-label="当前网络概览">
          <p class="graph-section-label">当前网络</p>
          <dl class="graph-summary-counts">
            <div><dt>节点</dt><dd>{{ visibleNodes.length }}</dd></div>
            <div><dt>关系</dt><dd>{{ visibleEdges.length }}</dd></div>
          </dl>
          <p>点击画布中的节点或连线，查看实体、关系方向与可追溯来源。</p>
        </section>

        <section v-if="kindCounts.length" class="graph-legend-section" aria-label="节点类型">
          <p class="graph-section-label">节点类型</p>
          <ul class="graph-kind-legend">
            <li v-for="item in kindCounts" :key="item.kind">
              <i :class="`kind-${item.kind}`" aria-hidden="true"></i>
              <span>{{ item.label }}</span>
              <small>{{ item.count }}</small>
            </li>
          </ul>
        </section>

        <section v-if="relationCounts.length" class="graph-legend-section" aria-label="关系类型">
          <p class="graph-section-label">关系类型</p>
          <ul class="graph-relation-legend-list">
            <li v-for="item in relationCounts" :key="item.type">
              <span>{{ item.label }}</span>
              <small>{{ item.count }}</small>
            </li>
          </ul>
        </section>

        <p class="graph-relation-note">画布仅绘制服务返回的实体和关系；结构相邻不表示必然因果，也不表示血液会直接流过。</p>
      </template>
    </aside>
  </section>
</template>

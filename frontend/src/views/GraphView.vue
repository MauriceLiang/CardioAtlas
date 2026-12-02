<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import SourceList from '../components/SourceList.vue'
import ForceGraphCanvas from '../components/graph/ForceGraphCanvas.vue'
import { getEntity, getGraphOverview, getGraphPath, getGraphStats, getNeighborhood, getVisualManifest, listEntities } from '../api/graph'
import type { Entity, GraphEdge, GraphNode, GraphStats } from '../api/graph'
import type { GraphResult } from '../lib/graph/graphPhysics'
import { createQueryGate } from '../lib/graph/queryGate'
import { createMeshEntityIds } from '../lib/visualTargets.mjs'

const route = useRoute()
const router = useRouter()
const startId = ref(typeof route.query.entityId === 'string' ? route.query.entityId : '')
const targetId = ref('')
const startSearch = ref('')
const targetSearch = ref('')
const activeQuery = ref<'neighborhood' | 'path'>('neighborhood')
const entityOptions = ref<Entity[]>([])
const meshEntityIds = ref(new Set<string>())
const renderResult = shallowRef<GraphResult | null>(null)
const stats = ref<GraphStats | null>(null)
const loading = ref(false)
const error = ref('')
const selectedEdge = ref<GraphEdge | null>(null)
const selectedNode = ref<GraphNode | null>(null)
const selectedEntity = ref<Entity | null>(null)
const nodeLoading = ref(false)
const nodeError = ref('')
const lifecycleController = new AbortController()
const queryMode = ref<'overview' | 'neighborhood' | 'path' | null>(null)
let queryController: AbortController | null = null
let detailController: AbortController | null = null
const queryGate = createQueryGate()

function filterEntities(query: string) {
  const normalized = query.trim().toLocaleLowerCase()
  if (!normalized) return entityOptions.value
  return entityOptions.value.filter((entity) => `${entity.zhName} ${entity.enName || ''} ${entity.id}`.toLocaleLowerCase().includes(normalized))
}
const filteredStartOptions = computed(() => filterEntities(startSearch.value))
const filteredTargetOptions = computed(() => filterEntities(targetSearch.value))
const visibleNodes = computed<readonly GraphNode[]>(() => renderResult.value?.nodes ?? [])
const visibleEdges = computed<readonly GraphEdge[]>(() => renderResult.value?.edges ?? [])
const committedMode = computed(() => renderResult.value?.mode ?? null)
const selectedNodeEdges = computed(() => {
  const selectedId = selectedNode.value?.id
  return selectedId
    ? visibleEdges.value.filter((edge) => edge.fromId === selectedId || edge.toId === selectedId)
    : []
})

interface SelectedRelationItem {
  edge: GraphEdge
  label: string
  outgoing: boolean
}

const relationTypeOrder = ['PART_OF', 'SUPPLIES', 'AFFECTS', 'MAY_CONTRIBUTE_TO', 'MAY_PRESENT_WITH', 'ILLUSTRATED_BY', 'SUPPORTED_BY', 'ABOUT']

const selectedNodeRelationGroups = computed(() => {
  const selectedId = selectedNode.value?.id
  if (!selectedId) return []
  const groups = new Map<string, { type: string; label: string; items: SelectedRelationItem[] }>()
  for (const edge of selectedNodeEdges.value) {
    const outgoing = edge.fromId === selectedId
    const otherId = outgoing ? edge.toId : edge.fromId
    let group = groups.get(edge.type)
    if (!group) {
      group = { type: edge.type, label: relationLabel(edge.type), items: [] }
      groups.set(edge.type, group)
    }
    group.items.push({ edge, label: graphNodeLabel(otherId), outgoing })
  }
  return [...groups.values()].sort((left, right) => {
    const leftIndex = relationTypeOrder.indexOf(left.type)
    const rightIndex = relationTypeOrder.indexOf(right.type)
    return (leftIndex === -1 ? relationTypeOrder.length : leftIndex) - (rightIndex === -1 ? relationTypeOrder.length : rightIndex)
      || right.items.length - left.items.length
  })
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
  AFFECTS: '影响',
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

function filterStartOptions(query: string) {
  startSearch.value = query
}

function resetStartSearch() {
  startSearch.value = ''
}

function handleStartChange(value: string | null) {
  resetStartSearch()
  if (value) void loadNeighborhood()
  else void loadOverview()
}

function handlePathStartChange(value: string | null) {
  resetStartSearch()
  if (!value) void loadOverview()
}

const queryActionLabel = computed(() => {
  if (loading.value) return '查询中…'
  return startId.value.trim() ? '查看 2 跳邻域' : '查看完整图谱'
})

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
  await Promise.all([loadStats(), loadEntityOptions()])
  if (startId.value) void loadNeighborhood()
  else void loadOverview()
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
  if (queryMode.value === 'overview') {
    void loadOverview()
    return
  }
  void initializeGraph()
}

function beginQuery() {
  queryController?.abort()
  const controller = new AbortController()
  queryController = controller
  const generation = queryGate.begin()
  return { controller, generation }
}

function commitResult(result: GraphResult) {
  renderResult.value = result
  queryMode.value = result.mode
  if (selectedNode.value) {
    const nextNode = result.nodes.find((node) => node.id === selectedNode.value?.id)
    if (nextNode) {
      selectedNode.value = nextNode
    } else {
      detailController?.abort()
      selectedNode.value = null
      selectedEntity.value = null
      nodeError.value = ''
      nodeLoading.value = false
    }
  }
  if (selectedEdge.value) {
    selectedEdge.value = result.edges.find((edge) => edge.id === selectedEdge.value?.id) ?? null
  }
}

async function loadOverview() {
  queryMode.value = 'overview'
  loading.value = true
  error.value = ''
  const { controller, generation } = beginQuery()
  if (route.query.entityId) await router.replace({ path: '/graph' })
  if (!queryGate.isCurrent(generation)) return
  try {
    const data = (await getGraphOverview(controller.signal)).data
    if (!queryGate.isCurrent(generation)) return
    commitResult({
      key: `overview:${data.graphVersion}`,
      nodes: data.nodes,
      edges: data.edges,
      centerId: null,
      mode: 'overview',
      graphVersion: data.graphVersion,
    })
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') return
    if (queryGate.isCurrent(generation)) {
      error.value = cause instanceof Error ? cause.message : '完整图谱暂不可用'
    }
  } finally {
    if (queryGate.isCurrent(generation)) loading.value = false
  }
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
  const { controller, generation } = beginQuery()
  if (route.query.entityId !== entityId) await router.replace({ path: '/graph', query: { entityId } })
  if (!queryGate.isCurrent(generation)) return
  try {
    const data = (await getNeighborhood(entityId, 2, controller.signal)).data
    if (!queryGate.isCurrent(generation)) return
    commitResult({
      key: `neighborhood:${entityId}:${data.graphVersion}`,
      nodes: data.nodes,
      edges: data.edges,
      centerId: entityId,
      mode: 'neighborhood',
      graphVersion: data.graphVersion,
    })
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') return
    if (queryGate.isCurrent(generation)) {
      error.value = cause instanceof Error ? cause.message : '图谱邻域暂不可用'
    }
  } finally {
    if (queryGate.isCurrent(generation)) loading.value = false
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
  const { controller, generation } = beginQuery()
  try {
    const data = (await getGraphPath(fromId, toId, 3, controller.signal)).data
    if (!queryGate.isCurrent(generation)) return
    commitResult({
      key: `path:${fromId}:${toId}:${data.found ? 'found' : 'empty'}:${data.nodes.length}:${data.edges.length}`,
      nodes: data.found ? data.nodes : [],
      edges: data.found ? data.edges : [],
      centerId: fromId,
      mode: 'path',
    })
    if (!data.found) error.value = '没有找到带有来源链的有向关系路径。'
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') return
    if (queryGate.isCurrent(generation)) {
      error.value = cause instanceof Error ? cause.message : '关系路径暂不可用'
    }
  } finally {
    if (queryGate.isCurrent(generation)) loading.value = false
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
    const entity = (await getEntity(node.id, controller.signal)).data.entity
    if (detailController !== controller || selectedNode.value?.id !== node.id) return
    selectedEntity.value = entity
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') return
    if (detailController === controller && selectedNode.value?.id === node.id) {
      nodeError.value = cause instanceof Error ? cause.message : '实体详情暂不可用'
    }
  } finally {
    if (detailController === controller) nodeLoading.value = false
  }
}

function selectNodeById(id: string) {
  const node = visibleNodes.value.find((item) => item.id === id)
  if (node) void loadNodeDetails(node)
}

function selectEdgeById(id: string) {
  const edge = visibleEdges.value.find((item) => item.id === id)
  if (edge) selectEdge(edge)
}

function selectEdge(edge: GraphEdge) {
  detailController?.abort()
  selectedEdge.value = edge
  selectedNode.value = null
  selectedEntity.value = null
  nodeError.value = ''
  nodeLoading.value = false
}

function clearSelection() {
  detailController?.abort()
  selectedEdge.value = null
  selectedNode.value = null
  selectedEntity.value = null
  nodeError.value = ''
  nodeLoading.value = false
}

onMounted(() => {
  if (startId.value) {
    void loadStats()
    void loadEntityOptions()
    void loadNeighborhood()
  } else {
    void initializeGraph()
  }
})

watch(() => route.query.entityId, (value) => {
  const nextId = typeof value === 'string' ? value : ''
  if (nextId === startId.value) return
  startId.value = nextId
  if (nextId) {
    void loadNeighborhood()
    return
  }
  clearSelection()
  void loadOverview()
})

onBeforeUnmount(() => {
  lifecycleController.abort()
  queryController?.abort()
  detailController?.abort()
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
                @change="handleStartChange"
                @visible-change="handleStartVisible"
              >
                <el-option v-for="entity in filteredStartOptions" :key="entity.id" :value="entity.id" :label="entity.zhName" :title="`${entity.enName || entity.zhName} · ${entity.id}`" />
              </el-select>
            </label>
            <button class="primary-button" type="button" :disabled="loading" @click="startId.trim() ? loadNeighborhood() : loadOverview()">{{ queryActionLabel }}</button>
          </div>
        </div>

        <div v-else class="graph-query-block" role="group" aria-label="查询有向路径">
          <div class="graph-query-heading">
            <h2 class="graph-section-label">有向路径</h2>
            <span>最多 3 跳</span>
          </div>
          <div class="graph-input-group graph-input-stacked">
            <label>
              <span>起点实体</span>
              <el-select
                v-model="startId"
                class="graph-entity-select"
                aria-label="起点实体"
                placeholder="搜索起点实体"
                filterable
                clearable
                :filter-method="filterStartOptions"
                popper-class="graph-select-popper"
                @change="handlePathStartChange"
                @visible-change="handleStartVisible"
              >
                <el-option v-for="entity in filteredStartOptions" :key="entity.id" :value="entity.id" :label="entity.zhName" :title="`${entity.enName || entity.zhName} · ${entity.id}`" />
              </el-select>
            </label>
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

      <p v-if="error" class="inline-error graph-error" role="alert">
        {{ error }} <button class="text-action" type="button" @click="retry">重试</button>
      </p>
    </aside>

    <main class="graph-network-panel" aria-label="知识关系网络">
      <header class="graph-network-heading">
        <div>
          <h2>{{ committedMode === 'path' ? '有向关系路径' : committedMode === 'overview' ? '完整知识图谱' : renderResult?.nodes.length ? `${graphNodeLabel(startId)}关系网络` : '关系网络' }}</h2>
          <span>{{ loading ? (renderResult ? '正在查询，显示上一次结果…' : '正在查询…') : renderResult?.graphVersion ? `数据版本 ${renderResult.graphVersion}` : '仅显示当前模式可查询的关系' }}</span>
        </div>
        <div v-if="renderResult" class="graph-result-counts">
          <span><strong>{{ renderResult.nodes.length }}</strong> 个节点</span>
          <span><strong>{{ renderResult.edges.length }}</strong> 条关系</span>
        </div>
      </header>

      <section class="graph-workspace" aria-label="知识关系可视化">
        <ForceGraphCanvas
          :result="renderResult"
          :selected-node-id="selectedNode?.id ?? null"
          :selected-edge-id="selectedEdge?.id ?? null"
          :relation-label="relationLabel"
          @node-select="selectNodeById"
          @edge-select="selectEdgeById"
          @clear-selection="clearSelection"
        />
        <div v-if="(renderResult?.nodes.length ?? 0) === 0" class="graph-empty" data-testid="graph-empty">
          <strong>{{ loading ? '正在读取图谱关系…' : committedMode === 'overview' ? '当前没有可展示的图谱关系' : committedMode ? '当前查询没有可展示的关系' : '选择中心实体查看关系' }}</strong>
          <p v-if="stats">当前可查询数据包含 {{ stats.entityCount }} 个实体、{{ stats.relationCount }} 条关系。</p>
          <p v-else>正在读取实际图谱统计；连接失败时不会回退到预绘制的示例数据。</p>
        </div>
      </section>
      <details v-if="visibleNodes.length || visibleEdges.length" class="graph-accessible-index">
        <summary>用列表浏览节点与关系 <span>{{ visibleNodes.length }} 个节点 · {{ visibleEdges.length }} 条关系</span></summary>
        <nav class="graph-accessible-list" aria-label="键盘可操作的图谱内容">
          <div v-if="visibleNodes.length" class="graph-accessible-group">
            <span>节点</span>
            <button v-for="node in visibleNodes" :key="node.id" type="button" @click="selectNodeById(node.id)">{{ node.label }}</button>
          </div>
          <div v-if="visibleEdges.length" class="graph-accessible-group">
            <span>关系</span>
            <button
              v-for="edge in visibleEdges"
              :key="edge.id"
              type="button"
              :title="`${edge.fromId} → ${edge.toId}`"
              :aria-label="`${relationLabel(edge.type)}：${graphNodeLabel(edge.fromId)}到${graphNodeLabel(edge.toId)}，${edge.fromId}到${edge.toId}`"
              @click="selectEdgeById(edge.id)"
            >{{ relationLabel(edge.type) }} · {{ graphNodeLabel(edge.fromId) }} → {{ graphNodeLabel(edge.toId) }}</button>
          </div>
        </nav>
      </details>
      <footer class="graph-network-footer">
        <span>关系依据来源引用链绘制</span>
        <span>拖动节点 · 滚轮缩放 · 拖动空白平移 · 双击定位</span>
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
          <div class="graph-selected-relation graph-entity-detail">
            <span class="graph-entity-kind" :class="`kind-${selectedEntity.kind}`"><i aria-hidden="true"></i>{{ nodeLabel[selectedEntity.kind] }}</span>
            <strong>{{ selectedEntity.zhName }}</strong>
            <small v-if="selectedEntity.enName" class="graph-entity-en-name">{{ selectedEntity.enName }}</small>
          </div>
          <p class="graph-node-summary">{{ selectedEntity.summary }}</p>
          <div class="detail-links">
            <RouterLink :to="{ path: '/atlas', query: { entityId: selectedEntity.id } }">打开百科详情</RouterLink>
            <RouterLink v-if="meshEntityIds.has(selectedEntity.id)" :to="{ path: '/explore', query: { entityId: selectedEntity.id } }">在 3D 中定位</RouterLink>
          </div>
          <p v-if="selectedEntity.kind === 'anatomy' && !meshEntityIds.has(selectedEntity.id)" class="not-modeled-note graph-model-note">参考模型没有此实体的独立网格映射</p>
          <section class="graph-node-relations" aria-label="当前图谱中的直接关系">
            <header class="graph-node-section-heading">
              <h3>直接关系</h3>
              <span>{{ selectedNodeEdges.length }} 条</span>
            </header>
            <p class="graph-relation-hint">箭头相对当前实体</p>
            <div v-for="group in selectedNodeRelationGroups" :key="group.type" class="graph-relation-group">
              <p class="graph-relation-group-label">{{ group.label }} <span>{{ group.items.length }}</span></p>
              <ul class="graph-relation-chips">
                <li v-for="item in group.items" :key="item.edge.id">
                  <button
                    class="graph-node-relation"
                    type="button"
                    :title="`${graphNodeLabel(item.edge.fromId)} → ${graphNodeLabel(item.edge.toId)}`"
                    :aria-label="`${relationLabel(item.edge.type)}：${graphNodeLabel(item.edge.fromId)}到${graphNodeLabel(item.edge.toId)}，查看来源`"
                    @click="selectEdgeById(item.edge.id)"
                  >
                    <span class="graph-relation-direction" aria-hidden="true">{{ item.outgoing ? '→' : '←' }}</span>
                    <span class="graph-node-relation-target">{{ item.label }}</span>
                  </button>
                </li>
              </ul>
            </div>
            <p v-if="!selectedNodeEdges.length" class="graph-node-relations-empty">当前查询结果中没有与此实体直接相连的关系。</p>
          </section>
          <SourceList :source-ids="selectedEntity.sourceIds" label="查看该实体的来源" />
          <details class="technical-reference graph-entity-id">
            <summary>技术标识</summary>
            <code>{{ selectedEntity.id }}</code>
          </details>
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

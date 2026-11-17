<script setup lang="ts">
import cytoscape from 'cytoscape'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { getGraphPath, getGraphStats, getNeighborhood } from '../api/graph'
import type { GraphEdge, GraphNode, GraphStats, GraphView as GraphViewData } from '../api/graph'

const route = useRoute()
const startId = ref(typeof route.query.entityId === 'string' ? route.query.entityId : '')
const targetId = ref('')
const graph = ref<GraphViewData | null>(null)
const pathNodes = ref<GraphNode[]>([])
const pathEdges = ref<GraphEdge[]>([])
const stats = ref<GraphStats | null>(null)
const loading = ref(false)
const error = ref('')
const selectedEdge = ref<GraphEdge | null>(null)
const cyHost = ref<HTMLDivElement | null>(null)
const controller = new AbortController()
let cy: cytoscape.Core | null = null

const nodeLabel: Record<GraphNode['kind'], string> = {
  anatomy: '解剖',
  condition: '疾病主题',
  mechanism: '机制',
  symptom: '表现',
}

async function loadStats() {
  try {
    stats.value = (await getGraphStats(controller.signal)).data
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
      error.value = cause instanceof Error ? cause.message : '图谱统计暂不可用'
    }
  }
}

async function loadNeighborhood() {
  const entityId = startId.value.trim()
  if (!entityId) {
    error.value = '请输入已审核实体 ID。请勿输入个人健康信息。'
    return
  }
  loading.value = true
  error.value = ''
  graph.value = null
  pathNodes.value = []
  pathEdges.value = []
  selectedEdge.value = null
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
  loading.value = true
  error.value = ''
  graph.value = null
  selectedEdge.value = null
  try {
    const data = (await getGraphPath(fromId, toId, 3, controller.signal)).data
    pathNodes.value = data.nodes
    pathEdges.value = data.edges
    if (!data.found) error.value = '没有找到符合审核与来源条件的有向关系路径。'
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
      error.value = cause instanceof Error ? cause.message : '关系路径暂不可用'
    }
  } finally {
    loading.value = false
  }
}

function renderGraph() {
  if (!cy) return
  const nodes = graph.value?.nodes ?? pathNodes.value
  const edges = graph.value?.edges ?? pathEdges.value
  const elements: cytoscape.ElementDefinition[] = [
    ...nodes.map((node) => ({ data: { id: node.id, label: node.label, kind: nodeLabel[node.kind] } })),
    ...edges.map((edge) => ({
      data: { id: edge.id, source: edge.fromId, target: edge.toId, label: edge.type, relation: edge },
    })),
  ]
  cy.elements().remove()
  if (!elements.length) return
  cy.add(elements)
  cy.layout({ name: 'breadthfirst', directed: true, padding: 32, spacingFactor: 1.2 }).run()
}

onMounted(() => {
  if (!cyHost.value) return
  cy = cytoscape({
    container: cyHost.value,
    elements: [],
    minZoom: 0.35,
    maxZoom: 2.2,
    style: [
      { selector: 'node', style: { label: 'data(label)', 'text-wrap': 'wrap', 'text-max-width': '120px', 'font-size': '12px', color: '#f2f5fa', 'text-valign': 'center', 'text-halign': 'center', width: '120px', height: '50px', shape: 'round-rectangle', 'background-color': '#141a23', 'border-width': '1px', 'border-color': '#354259' } },
      { selector: 'edge', style: { label: 'data(label)', 'font-size': '9px', color: '#a9b1c0', 'text-background-color': '#0c1016', 'text-background-opacity': 1, 'text-background-padding': '3px', width: '1.5px', 'line-color': '#53617d', 'target-arrow-color': '#53617d', 'target-arrow-shape': 'triangle', 'curve-style': 'bezier' } },
      { selector: ':selected', style: { 'border-width': '3px', 'border-color': '#4c6fff', 'line-color': '#4c6fff', 'target-arrow-color': '#4c6fff' } },
    ],
    layout: { name: 'breadthfirst', directed: true, padding: 32 },
  })
  cy.on('tap', 'edge', (event) => {
    selectedEdge.value = event.target.data('relation') as GraphEdge
  })
  void loadStats()
  if (startId.value) void loadNeighborhood()
})

watch([graph, pathNodes, pathEdges], renderGraph, { deep: true })
watch(() => route.query.entityId, (value) => {
  startId.value = typeof value === 'string' ? value : ''
  if (startId.value) {
    void loadNeighborhood()
  } else {
    graph.value = null
    pathNodes.value = []
    pathEdges.value = []
    error.value = ''
  }
})
onBeforeUnmount(() => {
  controller.abort()
  cy?.destroy()
  cy = null
})
</script>

<template>
  <section class="graph-view">
    <aside class="graph-filter-rail" aria-label="图谱查询条件">
      <header class="graph-rail-heading">
        <h1>知识图谱</h1>
        <p>查看已审核结构与来源关系。</p>
      </header>

      <section class="graph-search-panel" aria-label="关系查询">
        <p class="graph-section-label">起始结构</p>
        <div class="graph-input-group graph-input-stacked">
          <label><span>中心实体 ID</span><input v-model="startId" maxlength="100" placeholder="anatomy.left_coronary_artery" autocomplete="off" /></label>
          <button class="primary-button" type="button" :disabled="loading" @click="loadNeighborhood">{{ loading ? '查询中…' : '查询 2 跳邻域' }}</button>
        </div>

        <p class="graph-section-label graph-section-gap">有向路径</p>
        <div class="graph-input-group graph-input-stacked">
          <label><span>终点实体 ID</span><input v-model="targetId" maxlength="100" placeholder="mechanism.coronary_stenosis" autocomplete="off" /></label>
          <button class="secondary-button" type="button" :disabled="loading" @click="findPath">查找最多 3 跳路径</button>
        </div>

        <p class="field-note">仅输入目录中的知识实体 ID。请勿输入个人健康描述、病历或正在发生的症状。</p>
      </section>

      <section class="graph-rail-stats" aria-label="已发布图谱统计">
        <p class="graph-section-label">发布统计</p>
        <div><span>实体</span><strong>{{ stats?.entityCount ?? '—' }}</strong></div>
        <div><span>关系</span><strong>{{ stats?.relationCount ?? '—' }}</strong></div>
        <div><span>来源</span><strong>{{ stats?.sourceCount ?? '—' }}</strong></div>
      </section>

      <p v-if="error" class="inline-error graph-error" role="status">{{ error }}</p>
      <p class="graph-rail-note">箭头表示来源中的关系方向，不代表诊断或必然因果。</p>
    </aside>

    <main class="graph-network-panel" aria-label="知识关系网络">
      <header class="graph-network-heading">
        <div>
          <strong>{{ graph?.nodes.length ? '查询结果' : '关系网络' }}</strong>
          <span>{{ loading ? '正在查询…' : graph?.graphVersion ? `图谱版本 ${graph.graphVersion}` : '仅显示审核后发布的关系' }}</span>
        </div>
        <div v-if="graph || pathNodes.length" class="graph-result-counts">
          <span>{{ graph?.nodes.length ?? pathNodes.length }} 个节点</span>
          <span>{{ graph?.edges.length ?? pathEdges.length }} 条关系</span>
        </div>
      </header>

      <section class="graph-workspace" aria-label="知识关系可视化">
        <div class="cytoscape-canvas" ref="cyHost" data-testid="graph-canvas"></div>
        <div v-if="(graph?.nodes.length ?? pathNodes.length) === 0" class="graph-empty" data-testid="graph-empty">
          <span class="graph-empty-mark" aria-hidden="true">↗</span>
          <strong>{{ loading ? '正在读取 Neo4j 图谱…' : '图谱内容等待审核后发布' }}</strong>
          <p v-if="stats">当前已发布 {{ stats.entityCount }} 个实体、{{ stats.relationCount }} 条关系。草稿不会显示为已发布图谱。</p>
          <p v-else>正在读取实际图谱统计；连接失败时不会回退到预绘制的示例数据。</p>
        </div>
      </section>
      <footer class="graph-network-footer">
        <span>关系类型 · 血流方向 / 解剖相连 / 组成关系</span>
        <span>拖动画布以调整视图</span>
      </footer>
    </main>

    <aside class="graph-relation-rail" aria-label="关系详情与来源">
      <header class="graph-rail-heading relation-rail-heading">
        <h2>关系详情</h2>
      </header>
      <template v-if="selectedEdge">
        <div class="graph-selected-relation">
          <span class="relation-kind">{{ selectedEdge.type }}</span>
          <strong>{{ selectedEdge.fromId }}</strong>
          <span class="relation-arrow" aria-hidden="true">↓</span>
          <strong>{{ selectedEdge.toId }}</strong>
        </div>
        <dl class="graph-relation-meta">
          <div><dt>Statement</dt><dd>{{ selectedEdge.statementId }}</dd></div>
          <div><dt>Source IDs</dt><dd>{{ selectedEdge.sourceIds.join('、') }}</dd></div>
        </dl>
        <p class="graph-relation-note">关系方向和语义依据实际审核资料；结构相邻不表示血液会直接流过。</p>
      </template>
      <div v-else class="graph-relation-empty">
        <span aria-hidden="true">⌁</span>
        <strong>选择一条关系</strong>
        <p>运行查询后，在网络中选择边，查看对应的陈述与来源 ID。</p>
      </div>
      <div class="graph-relation-legend">
        <p class="graph-section-label">阅读图谱</p>
        <div><i class="legend-node" aria-hidden="true"></i><span>实体节点</span></div>
        <div><i class="legend-edge" aria-hidden="true"></i><span>已审核关系</span></div>
        <small>画布仅绘制服务返回的实体和关系。</small>
      </div>
    </aside>
  </section>
</template>

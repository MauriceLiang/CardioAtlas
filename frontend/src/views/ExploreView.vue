<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import HeartCanvas from '../features/heart3d/HeartCanvas.vue'
import { createInitialMeshVisibility } from '../features/heart3d/modelViewConfig'
import { getMeshEducation, getVisualManifest } from '../api/graph'
import modelManifest from '../../../data/assets/model_asset_manifest.json'
import flowManifest from '../../../data/assets/hra_heart_flow_manifest.json'
import {
  exploreCanvasSettled,
  exploreFlight,
  exploreFlightLanded,
  markExploreCanvasSettled,
  setExploreTarget,
  startExploreFlight,
} from '../lib/exploreFlight'

const route = useRoute()
const router = useRouter()
const viewer = ref<InstanceType<typeof HeartCanvas> | null>(null)
const stage = ref<HTMLElement | null>(null)
const selected = ref<{ meshName: string; entityId: string | null } | null>(null)
const requestedEntityId = computed(() => typeof route.query.entityId === 'string' ? route.query.entityId : null)
const approvedEntityByMesh = ref(new Map<string, string>())
const approvedEntityIds = computed(() => new Set(approvedEntityByMesh.value.values()))
const entityId = computed(() => requestedEntityId.value && approvedEntityIds.value.has(requestedEntityId.value) ? requestedEntityId.value : null)
const entering = ref(Boolean(exploreFlight.value))
const flightLanded = ref(false)
const handoffReady = computed(() => entering.value && flightLanded.value && exploreCanvasSettled.value)
const filterText = ref('')
const internalView = ref(false)
const fallbackNotice = ref('')
const assetFailed = ref(false)
const manifestError = ref('')
const visibleMeshes = ref<Record<string, boolean>>(createInitialMeshVisibility())
const structures = modelManifest.asset.meshes
const visibleStructureCount = computed(() => Object.values(visibleMeshes.value).filter(Boolean).length)
const filteredStructures = computed(() => {
  const query = filterText.value.trim().toLocaleLowerCase()
  if (!query) return structures
  return structures.filter((item) =>
    [item.displayNameZh, item.sourceLabel, item.name, item.sourceConceptId || '']
      .some((value) => value.toLocaleLowerCase().includes(query)),
  )
})
const selectedStructure = computed(() =>
  modelManifest.asset.meshes.find((item) => item.name === selected.value?.meshName) || null,
)
const flowPhases = flowManifest.routes.phases
const selectedFlowPhases = computed(() => {
  const meshName = selected.value?.meshName
  if (!meshName) return []
  return flowPhases.filter((phase) => phase.routes.some((route) => route.meshNames.includes(meshName)))
})
const meshEducation = ref<Awaited<ReturnType<typeof getMeshEducation>>['data'] | null>(null)
const meshEducationLoading = ref(false)
const meshEducationError = ref('')
const meshEducationErrorCode = ref('')
const meshEducationRetryable = computed(() =>
  meshEducationErrorCode.value !== 'CONTENT_NOT_APPROVED' && meshEducationErrorCode.value !== 'NOT_FOUND',
)
let educationController: AbortController | null = null
let educationGeneration = 0

onBeforeRouteLeave(async (to) => {
  if (
    to.path !== '/' ||
    window.matchMedia('(prefers-reduced-motion: reduce)').matches ||
    window.matchMedia('(max-width: 760px)').matches ||
    exploreFlight.value
  ) return

  const rect = stage.value?.getBoundingClientRect()
  const frame = await viewer.value?.captureFrame()
  if (
    !frame || !rect ||
    rect.width <= 0 || rect.height <= 0 ||
    rect.bottom <= 0 || rect.top >= window.innerHeight ||
    rect.right <= 0 || rect.left >= window.innerWidth
  ) return

  startExploreFlight({
    frame,
    rect: { x: rect.x, y: rect.y, width: rect.width, height: rect.height },
    radius: '0px',
    direction: 'explore-to-home',
  })
  const image = new Image()
  image.src = frame
  await Promise.race([
    image.decode().catch(() => {}),
    new Promise((resolve) => { window.setTimeout(resolve, 60) }),
  ])
})

async function loadMeshEducation(sourceConceptId = selectedStructure.value?.sourceConceptId) {
  educationController?.abort()
  const controller = new AbortController()
  educationController = controller
  const generation = ++educationGeneration
  meshEducation.value = null
  meshEducationError.value = ''
  meshEducationErrorCode.value = ''
  if (!sourceConceptId) {
    meshEducationLoading.value = false
    return
  }

  meshEducationLoading.value = true
  try {
    const response = await getMeshEducation(sourceConceptId, controller.signal)
    if (generation === educationGeneration) meshEducation.value = response.data
  } catch (error) {
    if (generation === educationGeneration && !controller.signal.aborted) {
      const code = error instanceof Error && 'code' in error ? String(error.code || '') : ''
      meshEducationErrorCode.value = code
      meshEducationError.value = code === 'CONTENT_NOT_APPROVED'
        ? '该结构的介绍当前不可用；可在医学百科查看该条目的来源信息。'
        : code === 'NOT_FOUND'
          ? '该结构没有可供展示的介绍。'
          : '该结构的介绍暂时无法加载，请重试。'
    }
  } finally {
    if (generation === educationGeneration) meshEducationLoading.value = false
  }
}

watch(() => selectedStructure.value?.sourceConceptId, (sourceConceptId) => {
  void loadMeshEducation(sourceConceptId)
})
watch(requestedEntityId, (id) => {
  if (!id) selected.value = null
}, { immediate: true })
watch(exploreFlightLanded, (landed) => {
  if (landed) flightLanded.value = true
})
watch(exploreFlight, (state) => {
  if (!state) {
    entering.value = false
    flightLanded.value = false
  }
})

let manifestController: AbortController | null = null
let manifestGeneration = 0
async function loadApprovedMappings() {
  manifestController?.abort()
  const controller = new AbortController()
  manifestController = controller
  const generation = ++manifestGeneration
  manifestError.value = ''
  try {
    const response = await getVisualManifest(controller.signal)
    if (generation !== manifestGeneration) return
    const mappings = response.data.meshMappings.filter((mapping) => mapping.renderMode === 'mesh' && mapping.meshNames.length)
    approvedEntityByMesh.value = new Map(mappings.flatMap((mapping) => mapping.meshNames.map((meshName) => [meshName, mapping.entityId] as const)))
    if (requestedEntityId.value && !approvedEntityIds.value.has(requestedEntityId.value)) {
      fallbackNotice.value = '参考模型没有该实体的独立网格映射；页面不会用其他结构代替。可在百科中查看该条目的来源信息。'
    }
  } catch {
    if (generation === manifestGeneration && !(controller.signal.aborted)) {
      manifestError.value = '三维映射清单暂不可用；模型仍可浏览，但不会按实体 ID 定位。'
    }
  }
}

onMounted(() => {
  void loadApprovedMappings()
  requestAnimationFrame(() => {
    const element = stage.value
    if (!element) return
    const rect = element.getBoundingClientRect()
    setExploreTarget({ x: rect.x, y: rect.y, width: rect.width, height: rect.height })
  })
})
onBeforeUnmount(() => {
  manifestController?.abort()
  educationController?.abort()
})

function onAssetError(value: { mode: string; message: string }) {
  assetFailed.value = true
  fallbackNotice.value = `解剖定位模型载入失败（${value.message}）。可重试。`
  markExploreCanvasSettled()
}

function onAssetReady() {
  assetFailed.value = false
  markExploreCanvasSettled()
}

function onSelect(value: { meshName: string; entityId: string | null } | null) {
  selected.value = value ? { meshName: value.meshName, entityId: approvedEntityByMesh.value.get(value.meshName) || null } : null
  const query = { ...route.query }
  if (selected.value?.entityId) query.entityId = selected.value.entityId
  else delete query.entityId
  void router.replace({ query })
}

function onInternalViewChange(enabled: boolean) {
  internalView.value = enabled
}

function clearSelection() {
  if (viewer.value) {
    viewer.value.clearSelection()
    return
  }
  selected.value = null
  const query = { ...route.query }
  delete query.entityId
  void router.replace({ query })
}

function toggleMeshVisibility(meshName: string, event: Event) {
  const visible = (event.currentTarget as HTMLInputElement).checked
  visibleMeshes.value[meshName] = visible
  viewer.value?.setMeshVisible(meshName, visible)
}

function showAllMeshes() {
  visibleMeshes.value = Object.fromEntries(structures.map((item) => [item.name, true]))
  viewer.value?.showWholeModel()
}

function resetViewer() {
  internalView.value = false
  visibleMeshes.value = createInitialMeshVisibility()
  viewer.value?.reset()
}

function toggleInternalView() {
  internalView.value = !internalView.value
  viewer.value?.setInternalView(internalView.value)
}

function focusStructure(meshName: string) {
  if (!visibleMeshes.value[meshName]) {
    visibleMeshes.value[meshName] = true
    viewer.value?.setMeshVisible(meshName, true)
  }
  viewer.value?.selectMesh(meshName)
}

function isolateSelectedMesh() {
  if (!selected.value) return
  const meshName = selected.value.meshName
  visibleMeshes.value = Object.fromEntries(
    structures.map((item) => [item.name, item.name === meshName]),
  )
  viewer.value?.isolateMesh(meshName)
}
</script>

<template>
  <section class="explore-view" :class="{ 'is-entering': entering, 'is-landed': flightLanded, 'is-handoff-ready': handoffReady }">
    <div class="explore-layout">
      <aside class="structure-tree" aria-label="解剖结构浏览">
        <div class="structure-tree-head">
          <h1>解剖结构</h1>
          <span>HRA 源模型</span>
        </div>

        <div class="structure-explorer">
          <input
            v-model="filterText"
            class="structure-search"
            type="search"
            aria-label="搜索心脏结构"
            placeholder="搜索中文、英文或 ID"
          />
          <div class="structure-list-heading">
            <small>显示 {{ visibleStructureCount }}/{{ structures.length }}</small>
            <div class="structure-actions">
              <button type="button" @click="showAllMeshes">全部显示</button>
              <button type="button" :disabled="!selected" @click="isolateSelectedMesh">只看所选</button>
            </div>
          </div>
          <div class="structure-list" role="list" aria-label="心脏模型结构">
            <div
              v-for="item in filteredStructures"
              :key="item.name"
              class="structure-item"
              :class="{ 'is-selected': selected?.meshName === item.name }"
              :data-mesh-name="item.name"
              role="listitem"
            >
              <button class="structure-pick" type="button" @click="focusStructure(item.name)">
                <span>{{ item.displayNameZh }}</span>
                <small>{{ item.sourceLabel }}</small>
              </button>
              <label class="structure-visibility">
                <input
                  type="checkbox"
                  :aria-label="item.displayNameZh + ' 显示'"
                  :checked="visibleMeshes[item.name] !== false"
                  @change="toggleMeshVisibility(item.name, $event)"
                />
              </label>
            </div>
            <p v-if="!filteredStructures.length" class="structure-empty">没有匹配的模型结构。</p>
          </div>
        </div>

        <div class="tree-footer">
          <span class="status-dot" aria-hidden="true"></span>
          <div><strong>结构与知识分开管理</strong><small>仅定位清单中实际存在的网格</small></div>
        </div>
      </aside>

      <section class="viewer-card" aria-label="心脏解剖参考模型">
        <div class="viewer-toolbar">
          <div class="viewer-toolbar-main">
            <div class="toolbar-actions">
              <el-button
                size="small"
                :type="internalView ? 'primary' : 'default'"
                @click="toggleInternalView"
              >
                {{ internalView ? '关闭透视' : '心内透视' }}
              </el-button>
              <el-button
                size="small"
                circle
                class="toolbar-reset-button"
                aria-label="心脏聚焦"
                title="心脏聚焦"
                @click="resetViewer"
              >
                <svg class="toolbar-reset-icon" viewBox="0 0 20 20" aria-hidden="true">
                  <path d="M16.3 8.2A6.6 6.6 0 0 0 4.8 5.1L3.4 6.6" />
                  <path d="M3.4 3.8v2.8h2.8M3.7 11.8a6.6 6.6 0 0 0 11.5 3.1l1.4-1.5" />
                  <path d="M16.6 16.2v-2.8h-2.8" />
                </svg>
              </el-button>
            </div>
          </div>
        </div>
        <div class="model-notice-stack" aria-live="polite">
          <p v-if="manifestError" class="model-fallback-notice" role="alert">
            {{ manifestError }} <button class="text-action" type="button" @click="loadApprovedMappings">重试映射清单</button>
          </p>
          <p v-if="fallbackNotice" class="model-fallback-notice" role="status">
            {{ fallbackNotice }}
            <button v-if="assetFailed" class="text-action" type="button" @click="viewer?.retry()">重试模型</button>
          </p>
        </div>
        <div ref="stage" class="heart-transition-stage">
          <HeartCanvas
            ref="viewer"
            mode="reference"
            :entity-id="entityId"
            hide-credit
            @select="onSelect"
            @internal-view-change="onInternalViewChange"
            @asset-ready="onAssetReady"
            @asset-error="onAssetError"
          />
        </div>
      </section>

      <aside class="detail-card" aria-label="选中结构详情" :data-selected-entity-id="selected?.entityId || undefined">
        <template v-if="selected">
          <div class="detail-head">
            <h2 data-testid="selected-mesh">{{ selectedStructure?.displayNameZh || selected.meshName }}</h2>
            <button class="detail-clear" type="button" @click="clearSelection">清除选择</button>
          </div>

          <section class="detail-section detail-education" aria-labelledby="detail-education-heading" aria-live="polite">
            <h3 id="detail-education-heading" class="detail-section-label">解剖与作用</h3>
            <p v-if="meshEducationLoading" class="detail-status">正在加载该结构的介绍…</p>
            <p v-else-if="meshEducationError" class="detail-status" role="alert">
              {{ meshEducationError }}
              <button v-if="meshEducationRetryable" class="text-action" type="button" @click="loadMeshEducation()">重试</button>
            </p>
            <template v-else-if="meshEducation">
              <p data-testid="mesh-education-text">{{ meshEducation.textZh }}</p>
            </template>
            <p v-else class="detail-status">当前结构没有可显示的介绍。</p>
          </section>

          <section v-if="selectedFlowPhases.length" class="detail-section" aria-labelledby="detail-flow-heading">
            <h3 id="detail-flow-heading" class="detail-section-label">参与的血流演示</h3>
            <ul class="detail-flow-list">
              <li v-for="phase in selectedFlowPhases" :key="phase.phaseId">
                <RouterLink :to="{ path: '/flow', query: { mode: phase.mode, phase: phase.phaseId } }">
                  <span>{{ phase.title }}</span>
                  <small>{{ phase.mode === 'coronary' ? '冠脉模式' : '全心循环' }}</small>
                  <span class="detail-flow-arrow" aria-hidden="true">→</span>
                </RouterLink>
              </li>
            </ul>
          </section>

          <section v-if="meshEducation" class="detail-section detail-boundary" aria-labelledby="detail-boundary-heading">
            <h3 id="detail-boundary-heading" class="detail-section-label">学习边界</h3>
            <p>{{ meshEducation.disclaimer }}</p>
          </section>

          <section v-if="meshEducation?.sources.length" class="detail-section" aria-labelledby="detail-sources-heading">
            <h3 id="detail-sources-heading" class="detail-section-label">资料来源</h3>
            <ul class="detail-source-list">
              <li v-for="source in meshEducation.sources" :key="source.id">
                <a :href="source.url" target="_blank" rel="noreferrer">{{ source.title }}</a>
              </li>
            </ul>
          </section>
        </template>
        <p v-else class="empty-selection">选择一个心脏结构，查看解剖说明、相关血流演示与资料来源。</p>
      </aside>
    </div>
  </section>
</template>

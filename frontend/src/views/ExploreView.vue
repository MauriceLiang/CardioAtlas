<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import HeartCanvas from '../features/heart3d/HeartCanvas.vue'
import { createInitialMeshVisibility } from '../features/heart3d/modelViewConfig'
import { getMeshEducation, getVisualManifest } from '../api/graph'
import modelManifest from '../../../data/assets/model_asset_manifest.json'

type ModelMode = 'showcase' | 'reference'
type LearningLayer = { mode: ModelMode; title: string; intro: string }

const learningLayers: LearningLayer[] = [
  { mode: 'showcase', title: '整体外观', intro: '先观察写实模型呈现的整体形态和表面细节；它是单一外观网格，不提供内部结构拾取。' },
  { mode: 'reference', title: '细部定位', intro: '定位 51 个 HRA 源结构，包括瓣膜、乳头肌、心腔和心脏血管；位置来自参考模型的实际网格。' },
]

const route = useRoute()
const router = useRouter()
const viewer = ref<InstanceType<typeof HeartCanvas> | null>(null)
const selected = ref<{ meshName: string; entityId: string | null } | null>(null)
const requestedEntityId = computed(() => typeof route.query.entityId === 'string' ? route.query.entityId : null)
const approvedEntityByMesh = ref(new Map<string, string>())
const approvedEntityIds = computed(() => new Set(approvedEntityByMesh.value.values()))
const entityId = computed(() => requestedEntityId.value && approvedEntityIds.value.has(requestedEntityId.value) ? requestedEntityId.value : null)
const initialMode: ModelMode = requestedEntityId.value || route.query.mode === 'reference' ? 'reference' : 'showcase'
const activeMode = ref<ModelMode>(initialMode)
const activeLearningLayer = computed(() => learningLayers.findIndex((layer) => layer.mode === activeMode.value))
const outgoingMode = ref<ModelMode | null>(null)
const incomingReady = ref(false)
const filterText = ref('')
const internalView = ref(false)
const fallbackNotice = ref('')
const manifestError = ref('')
const assetFailedMode = ref<ModelMode | null>(null)
const visibleMeshes = ref<Record<string, boolean>>(createInitialMeshVisibility())
const structures = computed(() => activeMode.value === 'reference' ? modelManifest.asset.meshes : [])
const visibleStructureCount = computed(() => Object.values(visibleMeshes.value).filter(Boolean).length)
const filteredStructures = computed(() => {
  const query = filterText.value.trim().toLocaleLowerCase()
  if (!query) return structures.value
  return structures.value.filter((item) =>
    [item.displayNameZh, item.sourceLabel, item.name, item.sourceConceptId || '']
      .some((value) => value.toLocaleLowerCase().includes(query)),
  )
})
const selectedStructure = computed(() =>
  modelManifest.asset.meshes.find((item) => item.name === selected.value?.meshName) || null,
)
const meshEducation = ref<Awaited<ReturnType<typeof getMeshEducation>>['data'] | null>(null)
const meshEducationLoading = ref(false)
const meshEducationError = ref('')
let educationController: AbortController | null = null
let educationGeneration = 0

async function loadMeshEducation(sourceConceptId = selectedStructure.value?.sourceConceptId) {
  educationController?.abort()
  const controller = new AbortController()
  educationController = controller
  const generation = ++educationGeneration
  meshEducation.value = null
  meshEducationError.value = ''
  if (!sourceConceptId) {
    meshEducationLoading.value = false
    return
  }

  meshEducationLoading.value = true
  try {
    const response = await getMeshEducation(sourceConceptId, controller.signal)
    if (generation === educationGeneration) meshEducation.value = response.data
  } catch {
    if (generation === educationGeneration && !controller.signal.aborted) {
      meshEducationError.value = '该结构的介绍暂时无法加载，请重试。'
    }
  } finally {
    if (generation === educationGeneration) meshEducationLoading.value = false
  }
}

watch(() => selectedStructure.value?.sourceConceptId, (sourceConceptId) => {
  void loadMeshEducation(sourceConceptId)
})
watch(requestedEntityId, (id) => {
  if (!id) {
    selected.value = null
    return
  }
  if (activeMode.value !== 'reference') {
    activeMode.value = 'reference'
    visibleMeshes.value = createInitialMeshVisibility()
  }
}, { immediate: true })

function applyModelMode(mode: ModelMode, animate = true) {
  if (mode === activeMode.value) return false
  outgoingMode.value = animate ? activeMode.value : null
  incomingReady.value = false
  activeMode.value = mode
  selected.value = null
  internalView.value = false
  filterText.value = ''
  fallbackNotice.value = ''
  visibleMeshes.value = createInitialMeshVisibility()
  assetFailedMode.value = null
  return true
}

watch(() => route.query.mode, (mode) => {
  const routeMode: ModelMode = mode === 'reference' ? 'reference' : 'showcase'
  applyModelMode(routeMode, false)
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
})
onBeforeUnmount(() => {
  manifestController?.abort()
  educationController?.abort()
})

function setModelMode(mode: ModelMode, animate = true) {
  if (!applyModelMode(mode, animate)) return

  const query = { ...route.query }
  if (mode === 'showcase') {
    delete query.mode
    delete query.entityId
  } else {
    query.mode = 'reference'
  }
  delete query.demo
  delete query.sceneId
  delete query.mechanismId
  delete query.step
  void router.replace({ query })
}

function onAssetError(value: { mode: ModelMode; message: string }) {
  assetFailedMode.value = value.mode
  if (value.mode === 'reference') {
    outgoingMode.value = null
    incomingReady.value = false
    fallbackNotice.value = `解剖定位模型载入失败（${value.message}）。可重试，或返回写实外观模型。`
    return
  }
  const message = `写实外观模型载入失败（${value.message}），已切换到 HRA 解剖定位模型。`
  setModelMode('reference', false)
  fallbackNotice.value = message
}

function onAssetReady(value: { mode: ModelMode }) {
  if (value.mode === activeMode.value) assetFailedMode.value = null
  if (value.mode === activeMode.value && outgoingMode.value) incomingReady.value = true
}

function finishModelTransition(event: TransitionEvent) {
  if (event.target !== event.currentTarget || event.propertyName !== 'opacity' || !incomingReady.value) return
  outgoingMode.value = null
  incomingReady.value = false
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
  visibleMeshes.value = Object.fromEntries(structures.value.map((item) => [item.name, true]))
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
  visibleMeshes.value = Object.fromEntries(
    structures.value.map((item) => [item.name, item.name === selected.value?.meshName]),
  )
  viewer.value?.isolateMesh(selected.value.meshName)
}
</script>

<template>
  <section class="explore-view">
    <div class="explore-layout">
      <aside class="structure-tree" aria-label="解剖结构浏览">
        <div class="structure-tree-head">
          <h1>解剖结构</h1>
          <span>{{ activeMode === 'reference' ? `${structures.length} 个源网格` : `学习层级 · ${learningLayers[activeLearningLayer]?.title}` }}</span>
        </div>

        <div v-if="activeMode === 'reference'" class="structure-explorer">
          <div class="structure-list-heading">
            <div>
              <small>已显示 {{ visibleStructureCount }}/{{ structures.length }} 项 · 点击定位</small>
            </div>
            <div class="structure-actions">
              <button type="button" @click="showAllMeshes">全结构</button>
              <button type="button" :disabled="!selected" @click="isolateSelectedMesh">只看所选</button>
            </div>
          </div>
          <input
            v-model="filterText"
            class="structure-search"
            type="search"
            aria-label="搜索心脏结构"
            placeholder="搜索中文、英文或 ID"
          />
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
              <label class="structure-visibility" :aria-label="item.displayNameZh + ' 显示'">
                <input
                  type="checkbox"
                  :checked="visibleMeshes[item.name] !== false"
                  @change="toggleMeshVisibility(item.name, $event)"
                />
              </label>
            </div>
            <p v-if="!filteredStructures.length" class="structure-empty">没有匹配的模型结构。</p>
          </div>
        </div>

        <div v-else class="tree-placeholder">
          <span class="tree-placeholder-icon" aria-hidden="true">✳</span>
          <strong>写实心脏外观</strong>
          <p>这是用于整体外观导览的单一网格。要查看可搜索、显隐和定位的结构，请进入 HRA 细部定位。</p>
          <button class="secondary-button" type="button" @click="setModelMode('reference')">
            打开：细部定位
          </button>
        </div>

        <div class="tree-footer">
          <span class="status-dot" aria-hidden="true"></span>
          <div><strong>结构与知识分开管理</strong><small>仅定位清单中实际存在的网格</small></div>
        </div>
      </aside>

      <section class="viewer-card" :aria-label="activeMode === 'reference' ? '心脏解剖参考模型' : '写实心脏外观展示模型'">
        <div class="viewer-toolbar">
          <div class="viewer-toolbar-main">
            <div class="toolbar-title">
              <span class="status-dot" aria-hidden="true"></span>
              <span>拖动旋转 · 滚轮缩放</span>
            </div>
            <div class="model-mode-switch" role="group" aria-label="选择心脏模型">
              <button type="button" :aria-pressed="activeMode === 'showcase'" @click="setModelMode('showcase')"><small>01</small>整体外观</button>
              <button type="button" :aria-pressed="activeMode === 'reference'" @click="setModelMode('reference')"><small>02</small>细部定位</button>
            </div>
            <div class="toolbar-actions">
              <el-button
                v-if="activeMode === 'reference'"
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
                :aria-label="activeMode !== 'reference' ? '重置视角' : '心脏聚焦'"
                :title="activeMode !== 'reference' ? '重置视角' : '心脏聚焦'"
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
            <button v-if="assetFailedMode === activeMode" class="text-action" type="button" @click="viewer?.retry()">重试模型</button>
          </p>
        </div>
        <div
          class="heart-transition-stage"
          :class="{ 'is-transitioning': outgoingMode, 'has-incoming': incomingReady }"
        >
          <div v-if="outgoingMode" :key="`out-${outgoingMode}`" class="heart-transition-layer heart-transition-outgoing" aria-hidden="true" inert>
            <HeartCanvas :mode="outgoingMode" :entity-id="null" hide-credit />
          </div>
          <div
            :key="`in-${activeMode}`"
            class="heart-transition-layer heart-transition-incoming"
            :class="{ 'is-ready': incomingReady }"
            @transitionend="finishModelTransition"
          >
            <HeartCanvas
              ref="viewer"
              :mode="activeMode"
              :entity-id="entityId"
              hide-credit
              @select="onSelect"
              @internal-view-change="onInternalViewChange"
              @asset-ready="onAssetReady"
              @asset-error="onAssetError"
            />
          </div>
          <p v-if="outgoingMode && !incomingReady" class="model-transition-status" role="status">
            正在准备{{ activeMode === 'reference' ? '解剖定位模型' : '写实外观模型' }}，当前模型仍可查看…
          </p>
        </div>
      </section>

      <aside class="detail-card" :aria-label="activeMode === 'showcase' ? '心脏与冠心病介绍' : '选中结构详情'">
        <template v-if="activeMode === 'showcase'">
          <nav class="model-learning-path" aria-label="心脏模型学习层级">
            <div class="model-learning-heading">
              <strong>学习层级</strong>
              <span>由外观到细部</span>
            </div>
            <ol>
              <li v-for="(layer, index) in learningLayers" :key="layer.mode" :class="{ 'is-active': activeMode === layer.mode, 'is-complete': index < activeLearningLayer }">
                <button type="button" :aria-current="activeMode === layer.mode ? 'step' : undefined" @click="setModelMode(layer.mode)">
                  <span>{{ String(index + 1).padStart(2, '0') }}</span>
                  <strong>{{ layer.title }}</strong>
                </button>
              </li>
            </ol>
            <p>{{ learningLayers[activeLearningLayer]?.intro }}</p>
          </nav>

          <div class="heart-intro-content" aria-label="心脏与冠心病介绍">
            <section aria-labelledby="heart-intro-title">
              <h3 id="heart-intro-title">认识心脏</h3>
              <p>心脏是一台由心肌构成的泵，分为左右两侧，每侧各有一个心房和一个心室。心房接收回流血液，心室负责把血液泵出；四个瓣膜随心腔活动开合，帮助血液沿正确方向流动。</p>
              <p>全身回流的低氧血先进入右心，再由右心室送往肺部；血液在肺部获得氧气后回到左心，经左心室和主动脉输送至全身。这构成两个连续的循环回路。</p>
              <p>心肌本身也需要氧气和营养。左右冠状动脉从主动脉分出，为心肌供血；因此，心脏既推动全身血液循环，也依赖自己的冠脉循环。</p>
              <p class="heart-intro-source">资料来源：
                <a href="https://www.nhlbi.nih.gov/health/heart/anatomy" target="_blank" rel="noreferrer">NHLBI 心脏结构</a>
                · <a href="https://www.nhlbi.nih.gov/health/heart/blood-flow?c=METABOLISM" target="_blank" rel="noreferrer">血液流动</a>
              </p>
            </section>

            <section aria-labelledby="coronary-intro-title">
              <h3 id="coronary-intro-title">认识冠心病</h3>
              <p>冠心病关注的是为心肌供血的冠状动脉。当冠脉无法充分满足心肌的血液与氧气需求时，心肌供血可能受到影响。</p>
              <p>一种常见机制是动脉粥样硬化：斑块在冠状动脉壁内逐渐累积，使血管变硬、变窄，减少流向心肌的血液；斑块相关血栓也可能进一步部分或完全阻断血流。冠状动脉功能异常或痉挛也可能影响供血。</p>
              <p class="heart-intro-disclaimer">以上为一般知识，不是患者影像或个人诊断；本模型不能判断个人冠脉是否狭窄或实际血流情况。</p>
              <p class="heart-intro-source">资料来源：
                <a href="https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes" target="_blank" rel="noreferrer">NHLBI 冠心病成因</a>
              </p>
            </section>
          </div>
        </template>

        <template v-else>
          <template v-if="selected">
            <h2 data-testid="selected-mesh">{{ selectedStructure?.displayNameZh || selected.meshName }}</h2>
            <dl v-if="selectedStructure" class="selected-structure-details">
              <div>
                <dt>HRA 源名称</dt>
                <dd>{{ selectedStructure.sourceLabel }}</dd>
              </div>
              <div>
                <dt>概念编号</dt>
                <dd>{{ selectedStructure.sourceConceptId }}</dd>
              </div>
            </dl>
            <p v-if="selected.entityId" class="entity-id" data-testid="selected-entity" :data-entity-id="selected.entityId">
              已关联知识实体：{{ selected.entityId }}
            </p>
            <p v-else class="unmapped-label">
              此模型结构尚未关联已审知识实体；下方介绍与 3D 网格分开展示。
            </p>
            <section class="mesh-education-content" aria-labelledby="mesh-education-heading" aria-live="polite">
              <h3 id="mesh-education-heading">{{ meshEducation?.title || '医学知识' }}</h3>
              <p v-if="meshEducationLoading" class="mesh-education-status">正在加载该结构的介绍…</p>
              <p v-else-if="meshEducationError" class="mesh-education-status" role="alert">
                {{ meshEducationError }}
                <button class="text-action" type="button" @click="loadMeshEducation()">重试</button>
              </p>
              <template v-else-if="meshEducation">
                <p data-testid="mesh-education-text">{{ meshEducation.textZh }}</p>
                <p class="mesh-education-disclaimer">{{ meshEducation.disclaimer }}</p>
                <p class="mesh-education-sources">资料来源：
                  <a
                    v-for="source in meshEducation.sources"
                    :key="source.id"
                    :href="source.url"
                    target="_blank"
                    rel="noreferrer"
                  >{{ source.title }}</a>
                </p>
              </template>
              <p v-else class="mesh-education-status">当前结构没有可显示的介绍。</p>
            </section>
            <button class="text-button clear-selection" type="button" @click="clearSelection">清除选择</button>
          </template>
          <p v-else class="empty-selection">选择一个心脏结构，查看对应的解剖介绍。</p>
        </template>
      </aside>
    </div>
  </section>
</template>

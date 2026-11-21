<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import HeartCanvas from '../features/heart3d/HeartCanvas.vue'
import HeartFlowDemo from '../features/heart3d/HeartFlowDemo.vue'
import { createInitialMeshVisibility } from '../features/heart3d/modelViewConfig'
import { getVisualManifest } from '../api/graph'
import modelManifest from '../../../data/assets/model_asset_manifest.json'
import flowManifest from '../../../data/assets/hra_heart_flow_manifest.json'

type ModelMode = 'previous' | 'reference'
type LearningLayer = { mode: ModelMode; title: string; intro: string }

const learningLayers: LearningLayer[] = [
  { mode: 'previous', title: '房室分区', intro: '通过分区模型认识左右心房、心室壁与心室腔、近端大血管及部分冠脉；此模型不含瓣膜或独立点选控制。' },
  { mode: 'reference', title: '细部定位', intro: '定位 51 个 HRA 源结构，包括瓣膜、乳头肌、心腔和心脏血管；位置来自参考模型的实际网格。' },
]

const route = useRoute()
const router = useRouter()
const viewer = ref<InstanceType<typeof HeartCanvas> | null>(null)
const selected = ref<{ meshName: string; entityId: string | null } | null>(null)
const requestedEntityId = computed(() => typeof route.query.entityId === 'string' ? route.query.entityId : null)
const flowDemoActive = computed(() => ['heart_flow', 'coronary_flow', 'coronary_cfd', 'coronary_stenosis'].includes(String(route.query.demo || '')))
const flowMode = ref<'whole' | 'coronary'>('whole')
const flowPhaseId = ref('systemic-venous-return')
const currentFlowPhase = computed(() => flowManifest.routes.phases.find((phase) => phase.phaseId === flowPhaseId.value) || null)
const flowPlaying = ref(true)
const flowSpeed = ref(1)
const flowTimeSeconds = ref(0)
const flowModelReady = ref(false)
const approvedEntityByMesh = ref(new Map<string, string>())
const approvedEntityIds = computed(() => new Set(approvedEntityByMesh.value.values()))
const entityId = computed(() => requestedEntityId.value && approvedEntityIds.value.has(requestedEntityId.value) ? requestedEntityId.value : null)
const initialMode: ModelMode = flowDemoActive.value
  ? 'reference'
  : route.query.mode === 'previous'
  ? 'previous'
  : 'reference'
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
watch(requestedEntityId, (id) => {
  if (flowDemoActive.value) return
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

watch(() => [route.query.mode, route.query.demo] as const, ([mode, demo]) => {
  const routeMode: ModelMode = demo === 'heart_flow' || demo === 'coronary_flow' || demo === 'coronary_cfd' || demo === 'coronary_stenosis'
    ? 'reference'
    : mode === 'previous'
      ? 'previous'
      : 'reference'
  applyModelMode(routeMode, false)
})
watch(flowDemoActive, (active) => {
  flowModelReady.value = false
  if (active) {
    flowMode.value = 'whole'
    flowPhaseId.value = 'systemic-venous-return'
    flowPlaying.value = true
    flowTimeSeconds.value = 0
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
  if (!flowDemoActive.value) void loadApprovedMappings()
})
onBeforeUnmount(() => manifestController?.abort())

function setModelMode(mode: ModelMode, animate = true) {
  if (!applyModelMode(mode, animate)) return

  const query = { ...route.query }
  query.mode = mode
  if (mode !== 'reference') delete query.entityId
  if (mode !== 'previous') {
    delete query.demo
    delete query.sceneId
    delete query.mechanismId
    delete query.step
  }
  void router.replace({ query })
}

function toggleFlowDemo() {
  const query = { ...route.query }
  if (flowDemoActive.value) {
    delete query.demo
    delete query.sceneId
    delete query.mechanismId
    delete query.step
    query.mode = 'reference'
    void router.replace({ query })
    return
  }

  applyModelMode('reference')
  delete query.entityId
  delete query.sceneId
  delete query.mechanismId
  delete query.step
  query.mode = 'reference'
  query.demo = 'heart_flow'
  flowPlaying.value = true
  flowTimeSeconds.value = 0
  flowModelReady.value = false
  void router.replace({ query })
}

function onFlowProgress(seconds: number) {
  flowTimeSeconds.value = seconds
}

function onFlowModeChange(mode: 'whole' | 'coronary') {
  flowMode.value = mode
  const first = flowManifest.routes.phases.find((phase) => phase.mode === mode)
  flowPhaseId.value = first?.phaseId || ''
  flowPlaying.value = true
  flowTimeSeconds.value = 0
}

function onFlowPhaseChange(phaseId: string) {
  flowPhaseId.value = phaseId
  flowTimeSeconds.value = 0
}

function toggleFlowPlayback() {
  flowPlaying.value = !flowPlaying.value
}

function resetFlow() {
  viewer.value?.resetFlow()
  flowTimeSeconds.value = 0
}

function onAssetError(value: { mode: ModelMode; message: string }) {
  assetFailedMode.value = value.mode
  if (flowDemoActive.value) {
    fallbackNotice.value = `HRA 心脏模型或血流路径载入失败（${value.message}）。`
    flowModelReady.value = false
    return
  }
  if (value.mode === 'reference') {
    outgoingMode.value = null
    incomingReady.value = false
    fallbackNotice.value = `解剖定位模型载入失败（${value.message}）。可重试，或切换到房室分区模型。`
    return
  }
  const modelName = '房室分区模型'
  const message = `${modelName}载入失败（${value.message}），已切换到解剖定位模型。`
  setModelMode('reference', false)
  fallbackNotice.value = message
}

function onAssetReady(value: { mode: ModelMode }) {
  if (value.mode === activeMode.value) assetFailedMode.value = null
  if (value.mode === activeMode.value) flowModelReady.value = flowDemoActive.value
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
          <h1>{{ flowDemoActive ? '心脏血液循环' : '解剖结构' }}</h1>
          <span>{{ flowDemoActive ? 'HRA 模型 · 51 个源网格' : activeMode === 'reference' ? `${structures.length} 个源网格` : `学习层级 · ${learningLayers[activeLearningLayer]?.title}` }}</span>
        </div>

        <div v-if="activeMode === 'reference'" class="structure-explorer">
          <div class="structure-list-heading">
            <div>
              <p class="eyebrow">模型结构</p>
              <small>显示 {{ visibleStructureCount }}/{{ structures.length }} · 点击定位</small>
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
          <strong>{{ flowDemoActive ? 'HRA 全心循环与冠脉动画' : '房室分区模型' }}</strong>
          <p v-if="flowDemoActive">在同一 HRA 心脏模型上逐步演示体循环、肺循环、四腔与瓣膜方向，并补充冠脉供血和冠状静脉回流。</p>
          <p v-else>该模型以 11 个网格呈现心房、心室壁与心室腔、近端血管及部分冠脉；细部结构可切换到 HRA 定位模型。</p>
          <button v-if="!flowDemoActive" class="secondary-button" type="button" @click="setModelMode('reference')">
            继续：细部定位
          </button>
        </div>

          <div v-if="!flowDemoActive" class="tree-footer">
          <span class="status-dot" aria-hidden="true"></span>
          <div><strong>结构与知识分开管理</strong><small>仅定位清单中实际存在的网格</small></div>
        </div>
      </aside>

      <section class="viewer-card" :aria-label="flowDemoActive ? 'HRA 心脏全循环与冠脉路径动画' : activeMode === 'reference' ? '心脏解剖参考模型' : '心腔与血管分区模型'">
        <div class="viewer-toolbar">
          <div class="viewer-toolbar-main">
            <div class="toolbar-title">
              <span class="status-dot" aria-hidden="true"></span>
              <span>{{ flowDemoActive ? '同一 HRA 模型叠加全心血流路径 · 可旋转、缩放' : '从房室分区到细部定位 · 可旋转、缩放' }}</span>
            </div>
            <div v-if="!flowDemoActive" class="model-mode-switch" role="group" aria-label="选择心脏模型">
              <button type="button" :aria-pressed="activeMode === 'previous'" @click="setModelMode('previous')"><small>01</small>房室分区</button>
              <button type="button" :aria-pressed="activeMode === 'reference'" @click="setModelMode('reference')"><small>02</small>细部定位</button>
            </div>
          </div>
          <div class="toolbar-actions">
            <el-button size="small" @click="viewer?.setView('front')">前向</el-button>
            <el-button size="small" @click="viewer?.setView('back')">后向</el-button>
            <el-button size="small" @click="viewer?.setView('left')">左侧</el-button>
            <el-button
              size="small"
              :type="flowDemoActive ? 'primary' : 'default'"
              :aria-pressed="flowDemoActive"
              @click="toggleFlowDemo"
            >
              {{ flowDemoActive ? '退出血流演示' : '心脏血流演示' }}
            </el-button>
            <el-button
              v-if="activeMode === 'reference'"
              size="small"
              :type="internalView ? 'primary' : 'default'"
              @click="toggleInternalView"
            >
              {{ internalView ? '关闭透视' : '心内透视' }}
            </el-button>
            <el-button size="small" @click="resetViewer">
              {{ activeMode !== 'reference' ? '重置视角' : '心脏聚焦' }}
            </el-button>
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
            <HeartCanvas :mode="outgoingMode" :entity-id="null" />
          </div>
          <div
            :key="`in-${activeMode}-${flowDemoActive ? 'flow' : 'anatomy'}`"
            class="heart-transition-layer heart-transition-incoming"
            :class="{ 'is-ready': incomingReady }"
            @transitionend="finishModelTransition"
          >
            <HeartCanvas
              ref="viewer"
              :mode="activeMode"
              :entity-id="entityId"
              :flow-demo="flowDemoActive"
              :flow-playing="flowPlaying"
              :flow-speed="flowSpeed"
              :flow-phase-id="flowPhaseId"
              @select="onSelect"
              @internal-view-change="onInternalViewChange"
              @asset-ready="onAssetReady"
              @asset-error="onAssetError"
              @flow-progress="onFlowProgress"
            />
          </div>
          <div v-if="flowDemoActive && currentFlowPhase" class="heart-flow-overlay" role="note">
            <strong>{{ currentFlowPhase.title }}</strong>
            <span v-for="path in currentFlowPhase.routes.slice(0, 3)" :key="path.routeId">{{ path.label }}</span>
            <small v-if="currentFlowPhase.routes.length > 3">另有 {{ currentFlowPhase.routes.length - 3 }} 条同阶段路径，详见右侧讲解。</small>
            <small v-else-if="!currentFlowPhase.routes.length">本阶段为模型外环节，不绘制虚构连线。</small>
          </div>
          <p v-if="outgoingMode && !incomingReady" class="model-transition-status" role="status">
            正在准备{{ activeMode === 'reference' ? '解剖定位模型' : '房室分区模型' }}，当前模型仍可查看…
          </p>
        </div>
        <div v-if="flowDemoActive" class="viewer-credit">
          Human Reference Atlas 心脏与血管模型 · CC BY 4.0；同一模型上叠加全心循环与冠脉路径动画。
        </div>
        <div v-else-if="activeMode === 'previous'" class="viewer-credit">
          BodyParts3D，© The Database Center for Life Science，CC BY 4.0；11 个分区网格由 OrganUI Heart 分发。
        </div>
        <div v-else class="viewer-credit">
          Human Reference Atlas (HuBMAP)，CC BY 4.0。模型由 CardioAtlas 合并官方男性心脏与心脏血管节点，保留源几何与源标签。
        </div>
      </section>

      <aside class="detail-card" :aria-label="flowDemoActive ? 'HRA 全心循环与冠脉路径说明' : '模型详情'">
        <nav v-if="!flowDemoActive" class="model-learning-path" aria-label="心脏模型学习层级">
          <div class="model-learning-heading">
            <strong>学习层级</strong>
            <span>由分区到细部</span>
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

        <HeartFlowDemo
          v-if="flowDemoActive"
          :mode="flowMode"
          :phase-id="flowPhaseId"
          :playing="flowPlaying"
          :time-seconds="flowTimeSeconds"
          :speed="flowSpeed"
          :ready="flowModelReady"
          @mode-change="onFlowModeChange"
          @phase-change="onFlowPhaseChange"
          @toggle-playback="toggleFlowPlayback"
          @reset="resetFlow"
          @speed-change="flowSpeed = $event"
        />

        <template v-else-if="activeMode === 'previous'">
          <p class="eyebrow">01 / 02 · 房室分区</p>
          <h2>心腔与血管分区</h2>
          <p class="source-label">BodyParts3D 派生模型 · 11 个独立网格。用于观察心房、心室壁与心室腔、近端大血管和部分冠脉。</p>
          <dl class="showcase-stats">
            <div><dt>结构部件</dt><dd>11</dd></div>
            <div><dt>顶点</dt><dd>56,404</dd></div>
            <div><dt>三角形</dt><dd>96,724</dd></div>
          </dl>
          <button class="primary-button mode-cta" type="button" @click="setModelMode('reference')">打开细部解剖定位</button>
          <div class="model-boundary">
            <strong>继续深入</strong>
            <p>当前网格不包含瓣膜，也不使用 HRA 知识映射。需要定位瓣膜、乳头肌和更多独立结构时，进入下一层细部定位。</p>
          </div>
          <p class="license-link">BodyParts3D · © The Database Center for Life Science · CC BY 4.0 · GLB 由 OrganUI Heart 分发。</p>
        </template>

        <template v-else>
          <p class="eyebrow">02 / 02 · 细部定位</p>
          <h2 data-testid="selected-mesh">{{ selectedStructure?.displayNameZh || selected?.meshName || '尚未选择结构' }}</h2>
          <p v-if="selectedStructure" class="source-label">
            {{ selectedStructure.sourceLabel }}<br><small>{{ selectedStructure.sourceConceptId }}</small>
          </p>
          <p v-if="selected?.entityId" class="entity-id" data-testid="selected-entity" :data-entity-id="selected.entityId">
            {{ selected.entityId }}
          </p>
          <p v-else-if="selected" class="unmapped-label">该结构尚未关联已审知识实体；名称和 ontology ID 来自 HRA 源清单。</p>
          <p v-else class="empty-selection">点击模型中的网格，或从已映射结构列表进入。</p>

          <div v-if="selected?.entityId" class="mapping-source-note">
            <strong>模型实体映射</strong>
            <p>实体 ID 与参考模型的实际网格名称关联，用于交互定位和来源追踪。</p>
          </div>

          <div class="model-boundary">
            <strong>模型范围</strong>
            <p>HRA 男性参考标本，静态用于解剖定位；默认聚焦心脏、冠脉与近端血管，远端血管可通过“全结构”查看。不含病灶或运动仿真。</p>
          </div>

          <button v-if="selected" class="text-button clear-selection" type="button" @click="clearSelection">
            清除选择
          </button>
        </template>
      </aside>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import SourceList from '../components/SourceList.vue'
import { getMechanism, getVisualScene, listMechanisms } from '../api/graph'
import type { Entity, Scene } from '../api/graph'

const route = useRoute()
const items = ref<Entity[]>([])
const scene = ref<Scene | null>(null)
const stepIndex = ref(0)
const loading = ref(false)
const isPlaying = ref(false)
const error = ref('')
let controller: AbortController | null = null
let requestGeneration = 0
let playbackTimer: ReturnType<typeof setInterval> | null = null
const activeStep = computed(() => scene.value?.steps[stepIndex.value] || null)
const diagramStage = computed(() => activeStep.value?.visualAction.parameters?.step || '')
const showsStenosisDiagram = computed(() => scene.value?.sceneId === 'scene.coronary_stenosis')

async function loadMechanisms() {
  controller?.abort()
  const currentController = new AbortController()
  controller = currentController
  const generation = ++requestGeneration
  pausePlayback()
  loading.value = true
  error.value = ''
  scene.value = null
  stepIndex.value = 0
  try {
    items.value = (await listMechanisms(currentController.signal)).data.items
    const sceneId = typeof route.query.sceneId === 'string' ? route.query.sceneId : ''
    const mechanismId = typeof route.query.mechanismId === 'string' ? route.query.mechanismId : ''
    if (sceneId) {
      scene.value = (await getVisualScene(sceneId, currentController.signal)).data
    } else if (mechanismId) {
      scene.value = (await getMechanism(mechanismId, currentController.signal)).data.scene
    }
    const requestedStep = typeof route.query.step === 'string' ? route.query.step : ''
    const requestedIndex = scene.value?.steps.findIndex((item) => item.stepId === requestedStep) ?? -1
    if (requestedIndex >= 0) stepIndex.value = requestedIndex
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError') && generation === requestGeneration) {
      error.value = cause instanceof Error ? cause.message : '机制知识暂不可用'
    }
  } finally {
    if (generation === requestGeneration) loading.value = false
  }
}

function pausePlayback() {
  if (playbackTimer) clearInterval(playbackTimer)
  playbackTimer = null
  isPlaying.value = false
}

function togglePlayback() {
  if (!scene.value || isPlaying.value) {
    pausePlayback()
    return
  }
  if (stepIndex.value >= scene.value.steps.length - 1) stepIndex.value = 0
  isPlaying.value = true
  playbackTimer = setInterval(() => {
    if (!scene.value || stepIndex.value + 1 >= scene.value.steps.length) {
      pausePlayback()
      return
    }
    stepIndex.value += 1
  }, 1800)
}

function resetScene() {
  pausePlayback()
  stepIndex.value = 0
}

watch(() => route.fullPath, loadMechanisms, { immediate: true })
onBeforeUnmount(() => {
  pausePlayback()
  controller?.abort()
})
</script>

<template>
  <section class="education-page">
    <div class="page-heading">
      <div>
        <h1>冠脉机制原理示意</h1>
        <p class="page-lead">分步查看通用机制图示；不模拟患者病灶，不提供狭窄百分比或血流计算。</p>
      </div>
      <RouterLink class="secondary-link" to="/explore">打开 3D 参考模型</RouterLink>
    </div>

    <section class="education-panel" aria-label="机制教学主题">
      <h2 class="education-panel-title">机制专题</h2>
      <p v-if="error" class="inline-error" role="alert">{{ error }} <button class="text-action" type="button" @click="loadMechanisms">重试</button></p>
      <section v-if="scene && activeStep" class="scene-step-panel" aria-label="原理示意步骤">
        <div>
          <p class="eyebrow">{{ scene.kind }} · {{ stepIndex + 1 }} / {{ scene.steps.length }}</p>
          <h2>{{ activeStep.label }}</h2>
          <p>{{ scene.disclaimer }}</p>
        </div>
        <figure v-if="showsStenosisDiagram" class="stenosis-diagram" :data-stage="diagramStage">
          <svg viewBox="0 0 500 210" role="img" :aria-labelledby="`stenosis-title-${diagramStage}`">
            <title :id="`stenosis-title-${diagramStage}`">冠状动脉 {{ activeStep.label }} 原理示意</title>
            <defs>
              <marker id="blood-flow-arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
                <path d="M0,0 L0,6 L7,3 z" fill="#9e3b37" />
              </marker>
            </defs>
            <text x="250" y="25" text-anchor="middle" class="diagram-label">血流方向示意</text>
            <rect x="24" y="48" width="452" height="112" rx="56" class="diagram-vessel-wall" />
            <rect x="40" y="67" width="420" height="74" rx="37" class="diagram-lumen" />
            <g v-if="diagramStage !== 'healthy'" class="diagram-plaque">
              <path v-if="diagramStage === 'plaque'" d="M178 68 C196 70 209 79 216 92 C208 97 194 100 178 99 C165 91 164 79 178 68Z" />
              <path v-if="diagramStage === 'plaque'" d="M326 140 C309 137 295 129 288 116 C297 109 311 107 326 109 C340 117 340 131 326 140Z" />
              <path v-if="diagramStage === 'narrowed' || diagramStage === 'reduced_supply_concept'" d="M173 68 C204 69 224 82 230 98 C213 105 194 106 173 100 C158 91 159 77 173 68Z" />
              <path v-if="diagramStage === 'narrowed' || diagramStage === 'reduced_supply_concept'" d="M331 140 C300 139 280 126 274 110 C291 103 310 102 331 108 C346 117 345 131 331 140Z" />
            </g>
            <g class="diagram-flow" :class="{ 'diagram-flow-limited': diagramStage === 'narrowed' || diagramStage === 'reduced_supply_concept' }">
              <path d="M76 104 H421" marker-end="url(#blood-flow-arrow)" />
              <path v-if="diagramStage === 'healthy'" d="M76 86 H421" marker-end="url(#blood-flow-arrow)" />
              <path v-if="diagramStage === 'healthy'" d="M76 122 H421" marker-end="url(#blood-flow-arrow)" />
            </g>
            <text x="250" y="187" text-anchor="middle" class="diagram-footnote">概念图示：不代表患者影像、定量狭窄或血流仿真</text>
          </svg>
          <figcaption>步骤：{{ activeStep.label }}。图示仅说明一般原理，不能用于判断个体病情。</figcaption>
        </figure>
        <ol class="scene-step-list" aria-label="场景步骤">
          <li v-for="(step, index) in scene.steps" :key="step.stepId">
            <button type="button" :aria-current="index === stepIndex ? 'step' : undefined" @click="pausePlayback(); stepIndex = index">{{ step.label }}</button>
          </li>
        </ol>
        <div class="topic-step-controls">
          <button class="secondary-button" type="button" :disabled="stepIndex === 0" @click="pausePlayback(); stepIndex -= 1">上一步</button>
          <button class="secondary-button" type="button" :disabled="stepIndex + 1 >= scene.steps.length" @click="pausePlayback(); stepIndex += 1">下一步</button>
          <button class="secondary-button" type="button" :aria-pressed="isPlaying" @click="togglePlayback">{{ isPlaying ? '暂停' : '播放' }}</button>
          <button class="secondary-button" type="button" @click="resetScene">重置</button>
        </div>
        <p v-if="isPlaying" class="playback-status" role="status">正在按步骤播放原理示意，每步约 1.8 秒。</p>
        <SourceList :source-ids="activeStep.sourceIds" label="查看当前步骤的来源" />
        <RouterLink class="secondary-link" :to="{ path: '/graph', query: { entityId: activeStep.visualAction.targetId } }">查看关联图谱</RouterLink>
      </section>
      <div v-if="loading && !items.length" class="education-empty" role="status">正在读取机制专题…</div>
      <div v-else-if="!items.length && !scene" class="education-empty" data-testid="mechanism-empty">
        <strong>当前没有可展示的机制示意脚本</strong>
        <p>斑块和管腔变化只在独立的原理示意图中展示，不在真实参考心脏模型上标记病灶。</p>
      </div>
      <ul v-else-if="items.length" class="education-list">
        <li v-for="item in items" :key="item.id">
          <RouterLink :to="{ path: '/mechanism', query: { mechanismId: item.id } }">
            <strong>{{ item.zhName }}</strong>
            <span>{{ item.summary }}</span>
          </RouterLink>
        </li>
      </ul>
    </section>

    <aside class="education-notice" role="note">
      <strong>模型范围</strong>
      <p>3D 心脏仅作来源模型的解剖定位参考；狭窄原理示意与真实参考模型分开展示。</p>
    </aside>
  </section>
</template>

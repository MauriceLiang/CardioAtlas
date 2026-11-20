<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import SourceList from '../../components/SourceList.vue'
import { getMechanism, getVisualScene } from '../../api/graph'
import type { Scene } from '../../api/graph'

const props = defineProps<{
  sceneId?: string | null
  mechanismId?: string | null
  step?: string | null
}>()
const emit = defineEmits<{ stepChange: [stepId: string] }>()

const scene = ref<Scene | null>(null)
const stepIndex = ref(0)
const loading = ref(false)
const error = ref('')
const empty = ref(false)
const isPlaying = ref(false)
const activeStep = computed(() => scene.value?.steps[stepIndex.value] || null)
const diagramStage = computed(() => activeStep.value?.visualAction.parameters?.step || '')

const stepNotes: Record<string, string> = {
  healthy: '主动脉根部发出左右冠状动脉，为心肌提供血液。模型高亮用于定位相关血管树。',
  plaque: '动脉粥样斑块累积可能使冠状动脉管腔变窄。剖面为独立概念图，不代表模型上的实际病灶。',
  narrowed: '管腔变窄可能影响血流；本演示不表示狭窄比例，也不评估个体血流情况。',
  reduced_supply_concept: '冠状动脉血流受限可能影响心肌供血。实际情况需由专业医疗人员评估。',
}

let controller: AbortController | null = null
let generation = 0
let playbackTimer: ReturnType<typeof setInterval> | null = null

function pausePlayback() {
  if (playbackTimer) clearInterval(playbackTimer)
  playbackTimer = null
  isPlaying.value = false
}

function applyRequestedStep(stepId: string | null | undefined) {
  if (!scene.value) return
  const index = scene.value.steps.findIndex((item) => item.stepId === stepId)
  stepIndex.value = index >= 0 ? index : 0
}

async function loadScene() {
  controller?.abort()
  const requestController = new AbortController()
  controller = requestController
  const currentGeneration = ++generation
  pausePlayback()
  loading.value = true
  error.value = ''
  empty.value = false
  scene.value = null
  stepIndex.value = 0
  try {
    const response = props.mechanismId
      ? await getMechanism(props.mechanismId, requestController.signal)
      : await getVisualScene(props.sceneId || 'scene.coronary_stenosis', requestController.signal)
    if (currentGeneration !== generation) return
    scene.value = 'scene' in response.data ? response.data.scene : response.data
    applyRequestedStep(props.step)
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError') && currentGeneration === generation) {
      const message = cause instanceof Error ? cause.message : ''
      if (/尚未审核发布|不存在|未找到|not found/i.test(message)) {
        empty.value = true
      } else {
        error.value = message || '冠脉供血演示暂不可用'
      }
    }
  } finally {
    if (currentGeneration === generation) loading.value = false
  }
}

function setStep(index: number, syncRoute = true) {
  if (!scene.value || index < 0 || index >= scene.value.steps.length) return
  stepIndex.value = index
  if (syncRoute && activeStep.value) emit('stepChange', activeStep.value.stepId)
}

function togglePlayback() {
  if (!scene.value || isPlaying.value) {
    pausePlayback()
    return
  }
  if (stepIndex.value >= scene.value.steps.length - 1) setStep(0)
  isPlaying.value = true
  playbackTimer = setInterval(() => {
    if (!scene.value || stepIndex.value + 1 >= scene.value.steps.length) {
      pausePlayback()
      return
    }
    setStep(stepIndex.value + 1)
  }, 2200)
}

function resetDemo() {
  pausePlayback()
  setStep(0)
}

watch(() => [props.sceneId, props.mechanismId], () => void loadScene(), { immediate: true })
watch(() => props.step, (step) => applyRequestedStep(step))
onBeforeUnmount(() => {
  pausePlayback()
  controller?.abort()
})
</script>

<template>
  <section class="coronary-flow-demo scene-step-panel" aria-label="冠脉供血演示步骤">
    <div class="flow-demo-heading">
      <p class="eyebrow">3D 解剖联动</p>
      <h2>冠脉供血与狭窄原理</h2>
      <p>左侧模型脉冲高亮主动脉与左右冠状动脉树，步骤图示解释一般机制。</p>
    </div>

    <div v-if="loading" class="flow-demo-status" role="status">正在读取步骤和来源…</div>
    <div v-else-if="empty" class="flow-demo-status is-empty" role="status">当前没有已发布的课程示意步骤；3D 模型仍可用于解剖观察。</div>
    <div v-else-if="error" class="flow-demo-status is-error" role="alert">
      {{ error }} <button class="text-action" type="button" @click="loadScene">重试</button>
    </div>
    <template v-else-if="scene && activeStep">
      <div class="flow-demo-current">
        <p class="eyebrow">步骤 {{ stepIndex + 1 }} / {{ scene.steps.length }}</p>
        <h3>{{ activeStep.label }}</h3>
        <p>{{ stepNotes[diagramStage] || scene.disclaimer }}</p>
      </div>

      <figure v-if="scene.sceneId === 'scene.coronary_stenosis'" class="stenosis-diagram flow-demo-diagram" :data-stage="diagramStage">
        <svg viewBox="0 0 500 210" role="img" :aria-labelledby="`stenosis-title-${diagramStage}`">
          <title :id="`stenosis-title-${diagramStage}`">冠状动脉 {{ activeStep.label }} 原理示意</title>
          <defs>
            <marker id="blood-flow-arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
              <path d="M0,0 L0,6 L7,3 z" fill="#9e3b37" />
            </marker>
          </defs>
          <text x="250" y="25" text-anchor="middle" class="diagram-label">管腔与血流方向概念</text>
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
          <text x="250" y="187" text-anchor="middle" class="diagram-footnote">独立原理图：非3D病灶、非定量狭窄、非流体仿真</text>
        </svg>
        <figcaption>本图解释概念变化；病灶没有添加到参考心脏模型中。</figcaption>
      </figure>

      <ol class="scene-step-list" aria-label="演示步骤">
        <li v-for="(step, index) in scene.steps" :key="step.stepId">
          <button type="button" :aria-current="index === stepIndex ? 'step' : undefined" @click="pausePlayback(); setStep(index)">{{ step.label }}</button>
        </li>
      </ol>
      <div class="topic-step-controls flow-demo-controls">
        <button class="secondary-button" type="button" :disabled="stepIndex === 0" @click="pausePlayback(); setStep(stepIndex - 1)">上一步</button>
        <button class="secondary-button" type="button" :disabled="stepIndex + 1 >= scene.steps.length" @click="pausePlayback(); setStep(stepIndex + 1)">下一步</button>
        <button class="secondary-button" type="button" :aria-pressed="isPlaying" @click="togglePlayback">{{ isPlaying ? '暂停' : '播放' }}</button>
        <button class="secondary-button" type="button" @click="resetDemo">重置</button>
      </div>
      <p v-if="isPlaying" class="playback-status" role="status">正在按步骤播放，每步约 2.2 秒。</p>
      <SourceList :source-ids="activeStep.sourceIds" label="当前步骤的公开来源" />
      <p class="flow-demo-boundary" role="note">{{ scene.disclaimer }}</p>
    </template>
  </section>
</template>

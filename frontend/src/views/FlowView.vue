<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import HeartCanvas from '../features/heart3d/HeartCanvas.vue'
import HeartFlowDemo from '../features/heart3d/HeartFlowDemo.vue'
import FlowNavigation from '../features/heart3d/FlowNavigation.vue'
import flowManifest from '../../../data/assets/hra_heart_flow_manifest.json'
import { resolveFlowRoute } from '../lib/workspaceRoutes.mjs'
import type { BlockagePoint } from '../lib/coronaryBlockage'

const route = useRoute()
const router = useRouter()
const viewer = ref<InstanceType<typeof HeartCanvas> | null>(null)
const flowPlaying = ref(true)
const flowSpeed = ref(1)
const flowTimeSeconds = ref(0)
const flowModelReady = ref(false)
const fallbackNotice = ref('')
const blockageMode = ref(false)
const blockagePoints = ref<BlockagePoint[]>([])
const blockageNotice = ref('')
const flowState = computed(() => resolveFlowRoute(
  route.query.mode,
  route.query.phase,
  flowManifest.routes.phases,
))
const currentFlowPhase = computed(() => flowManifest.routes.phases.find((phase) => phase.phaseId === flowState.value.phaseId) || null)

watch(
  () => [route.query.mode, route.query.phase] as const,
  ([mode, phase], previous) => {
    const next = resolveFlowRoute(mode, phase, flowManifest.routes.phases)
    if (mode !== next.mode || phase !== next.phaseId) {
      void router.replace({ path: '/flow', query: { mode: next.mode, phase: next.phaseId } })
      return
    }
    if (previous && (mode !== previous[0] || phase !== previous[1])) {
      flowPlaying.value = true
      flowTimeSeconds.value = 0
      viewer.value?.resetFlow()
    }
  },
  { immediate: true },
)

function selectMode(mode: 'whole' | 'coronary') {
  const firstPhase = flowManifest.routes.phases.find((phase) => phase.mode === mode)
  if (!firstPhase) return
  flowPlaying.value = true
  flowTimeSeconds.value = 0
  void router.push({ path: '/flow', query: { mode, phase: firstPhase.phaseId } })
}

function selectPhase(phaseId: string) {
  const phase = flowManifest.routes.phases.find((item) => item.phaseId === phaseId && item.mode === flowState.value.mode)
  if (!phase || phase.phaseId === flowState.value.phaseId) return
  flowPlaying.value = true
  flowTimeSeconds.value = 0
  void router.push({ path: '/flow', query: { mode: flowState.value.mode, phase: phase.phaseId } })
}

function onAssetReady(value: { mode: string }) {
  if (value.mode !== 'reference') return
  fallbackNotice.value = ''
  flowModelReady.value = true
}

function onAssetError(value: { mode: string; message: string }) {
  if (value.mode !== 'reference') return
  flowModelReady.value = false
  fallbackNotice.value = `HRA 心脏模型或血流路径载入失败（${value.message}）。`
}

function resetFlow() {
  viewer.value?.resetFlow()
  flowTimeSeconds.value = 0
}

function toggleBlockageMode() {
  blockageMode.value = !blockageMode.value
  blockageNotice.value = blockageMode.value ? '点击冠状动脉分支上的位置添加示意点。' : ''
}

function addBlockagePoint(value: { meshName: string; point: [number, number, number]; label: string }) {
  if (blockagePoints.value.length >= 5) {
    blockageNotice.value = '最多添加 5 个斑块示意点；可先移除旧点。'
    return
  }
  blockagePoints.value = [
    ...blockagePoints.value,
    { id: crypto.randomUUID?.() ?? `blockage-${Date.now()}-${Math.random().toString(16).slice(2)}`, ...value },
  ]
  blockageNotice.value = `已在${value.label}添加斑块示意点。`
}

function removeBlockagePoint(id: string) {
  blockagePoints.value = blockagePoints.value.filter((item) => item.id !== id)
}

function clearBlockagePoints() {
  blockagePoints.value = []
  blockageNotice.value = '已清除斑块示意点。'
}

function rejectBlockagePoint() {
  blockageNotice.value = '这里不是可标记的冠状动脉分支；请点击红色冠状动脉网格。'
}
</script>

<template>
  <section class="flow-view" aria-label="血流演示工作区">
    <div class="flow-layout">
      <FlowNavigation
        :mode="flowState.mode"
        :phase-id="flowState.phaseId"
        @mode-change="selectMode"
        @phase-change="selectPhase"
      />

      <section class="viewer-card flow-viewer" aria-label="HRA 心脏血流路径模型">
        <div class="viewer-toolbar flow-viewer-toolbar">
          <div class="viewer-toolbar-main">
            <div class="toolbar-title">
              <span class="status-dot" aria-hidden="true"></span>
              <span>当前路径叠加到 HRA 心脏参考模型</span>
            </div>
            <div class="toolbar-actions flow-view-actions">
              <button
                class="secondary-button flow-blockage-toggle"
                type="button"
                :aria-pressed="blockageMode"
                :title="blockageMode ? '退出斑块标记模式' : '在冠状动脉上添加斑块示意点'"
                @click="toggleBlockageMode"
              >{{ blockageMode ? '退出斑块标记' : '添加斑块点' }}</button>
              <el-button
                size="small"
                circle
                class="toolbar-reset-button"
                aria-label="重置视角"
                title="重置视角"
                @click="viewer?.reset()"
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
        <p v-if="fallbackNotice" class="model-fallback-notice flow-asset-notice" role="alert">
          {{ fallbackNotice }}
          <button class="text-action" type="button" @click="viewer?.retry()">重试模型</button>
        </p>
        <div class="flow-canvas-stage">
          <HeartCanvas
            ref="viewer"
            mode="reference"
            :entity-id="null"
            :flow-demo="true"
            :flow-playing="flowPlaying"
            :flow-speed="flowSpeed"
            :flow-phase-id="flowState.phaseId"
            :blockage-mode="blockageMode"
            :blockage-points="blockagePoints"
            hide-credit
            @asset-ready="onAssetReady"
            @asset-error="onAssetError"
            @flow-progress="flowTimeSeconds = $event"
            @blockage-add="addBlockagePoint"
            @blockage-reject="rejectBlockagePoint"
          />
          <div v-if="blockageMode" class="flow-blockage-overlay" role="status">
            斑块标记模式：点击冠状动脉分支添加示意点
          </div>
          <div v-if="currentFlowPhase" class="heart-flow-overlay" role="note">
            <strong>{{ currentFlowPhase.title }}</strong>
            <span v-for="path in currentFlowPhase.routes.slice(0, 2)" :key="path.routeId">{{ path.label }}</span>
            <small v-if="currentFlowPhase.routes.length > 2">另有 {{ currentFlowPhase.routes.length - 2 }} 条同阶段路径，详见讲解面板。</small>
            <small v-else-if="!currentFlowPhase.routes.length">本阶段为模型外环节；画布以相邻模型内路径作位置参考，不绘制虚构连线。</small>
          </div>
        </div>
      </section>

      <HeartFlowDemo
        class="flow-details"
        :mode="flowState.mode"
        :phase-id="flowState.phaseId"
        :playing="flowPlaying"
        :time-seconds="flowTimeSeconds"
        :speed="flowSpeed"
        :ready="flowModelReady"
        :blockage-mode="blockageMode"
        :blockage-points="blockagePoints"
        :blockage-notice="blockageNotice"
        @toggle-playback="flowPlaying = !flowPlaying"
        @reset="resetFlow"
        @speed-change="flowSpeed = $event"
        @toggle-blockage-mode="toggleBlockageMode"
        @remove-blockage="removeBlockagePoint"
        @clear-blockages="clearBlockagePoints"
      />
    </div>
  </section>
</template>

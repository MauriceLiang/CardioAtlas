<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import HeartCanvas from '../features/heart3d/HeartCanvas.vue'
import HeartFlowDemo from '../features/heart3d/HeartFlowDemo.vue'
import FlowNavigation from '../features/heart3d/FlowNavigation.vue'
import flowManifest from '../../../data/assets/hra_heart_flow_manifest.json'
import { resolveFlowRoute } from '../lib/workspaceRoutes.mjs'

const route = useRoute()
const router = useRouter()
const viewer = ref<InstanceType<typeof HeartCanvas> | null>(null)
const flowPlaying = ref(true)
const flowSpeed = ref(1)
const flowTimeSeconds = ref(0)
const flowModelReady = ref(false)
const fallbackNotice = ref('')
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
          <div class="toolbar-title">
            <span class="status-dot" aria-hidden="true"></span>
            <span>当前路径叠加到 HRA 心脏参考模型</span>
          </div>
          <div class="toolbar-actions flow-view-actions">
            <el-button size="small" @click="viewer?.setView('front')">前向</el-button>
            <el-button size="small" @click="viewer?.setView('back')">后向</el-button>
            <el-button size="small" @click="viewer?.setView('left')">左侧</el-button>
            <el-button size="small" @click="viewer?.reset()">重置视角</el-button>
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
            @asset-ready="onAssetReady"
            @asset-error="onAssetError"
            @flow-progress="flowTimeSeconds = $event"
          />
          <div v-if="currentFlowPhase" class="heart-flow-overlay" role="note">
            <strong>{{ currentFlowPhase.title }}</strong>
            <span v-for="path in currentFlowPhase.routes.slice(0, 2)" :key="path.routeId">{{ path.label }}</span>
            <small v-if="currentFlowPhase.routes.length > 2">另有 {{ currentFlowPhase.routes.length - 2 }} 条同阶段路径，详见讲解面板。</small>
            <small v-else-if="!currentFlowPhase.routes.length">本阶段为模型外环节，不绘制虚构连线。</small>
          </div>
        </div>
        <div class="viewer-credit">
          Human Reference Atlas 心脏与血管模型 · CC BY 4.0；血流路线为方向示意，不代表 CFD 或实测流速。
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
        @toggle-playback="flowPlaying = !flowPlaying"
        @reset="resetFlow"
        @speed-change="flowSpeed = $event"
      />
    </div>
  </section>
</template>

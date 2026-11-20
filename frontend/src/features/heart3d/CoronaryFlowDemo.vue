<script setup lang="ts">
import { computed } from 'vue'
import flowManifest from '../../../../data/assets/hra_coronary_flow_manifest.json'
import modelManifest from '../../../../data/assets/model_asset_manifest.json'

const props = defineProps<{
  playing: boolean
  timeSeconds: number
  speed: number
  ready: boolean
}>()
const emit = defineEmits<{
  togglePlayback: []
  reset: []
  speedChange: [speed: number]
}>()

const animationDuration = flowManifest.routes.animationDurationSeconds
const route = flowManifest.routes
const progress = computed(() => Math.min(Math.max(props.timeSeconds / animationDuration, 0), 1))
const speedOptions = [0.5, 1, 2]
</script>

<template>
  <section class="coronary-flow-demo scene-step-panel" aria-label="HRA 心脏模型冠脉路径动画控制">
    <div class="flow-demo-heading">
      <p class="eyebrow">HRA 心脏模型 · 网格配准路径</p>
      <h2>冠脉血流路径</h2>
      <p>动画叠加在当前心脏模型上；旋转、缩放时路径与模型保持一致。</p>
    </div>

    <div class="flow-route-card" aria-live="polite">
      <p class="eyebrow">入口 → 经过 → 终点</p>
      <ol>
        <li><span>入口</span><strong>{{ route.sourceLabel.replace('入口 · ', '') }}</strong></li>
        <li v-for="name in route.intermediateLabels" :key="name"><span>经过</span><strong>{{ name }}</strong></li>
        <li><span>终点</span><strong>{{ route.destinationLabel.replace('终点 · ', '') }}</strong></li>
      </ol>
      <p class="flow-route-title">{{ route.label }}</p>
    </div>

    <div class="flow-demo-current" aria-live="polite">
      <p class="eyebrow">{{ ready ? '路径已叠加到 HRA 模型' : '正在载入 HRA 模型与路径' }}</p>
      <h3>{{ playing ? '粒子沿冠脉路径前进' : '动画已暂停' }}</h3>
      <p>动画时间 {{ timeSeconds.toFixed(1) }} / {{ animationDuration.toFixed(1) }} 秒</p>
    </div>
    <div
      class="flow-cycle-track"
      role="progressbar"
      aria-label="冠脉路径动画进度"
      :aria-valuemin="0"
      :aria-valuemax="100"
      :aria-valuenow="Math.round(progress * 100)"
    >
      <span :style="{ width: `${progress * 100}%` }"></span>
    </div>

    <div class="topic-step-controls flow-demo-controls">
      <button class="secondary-button" type="button" :disabled="!ready" @click="emit('togglePlayback')">
        {{ playing ? '暂停动画' : '播放动画' }}
      </button>
      <button class="secondary-button" type="button" :disabled="!ready" @click="emit('reset')">从入口重播</button>
    </div>
    <div class="flow-speed-controls" role="group" aria-label="路径动画播放速度">
      <span>播放速度</span>
      <button
        v-for="option in speedOptions"
        :key="option"
        type="button"
        :aria-pressed="speed === option"
        @click="emit('speedChange', option)"
      >{{ option }}×</button>
    </div>

    <p class="flow-demo-boundary" role="note">
      路径由 HRA 源网格中的升主动脉、左冠状动脉和左前降支三段表面几何生成，并以网格最近接点连接。HRA 资产未提供管腔分割、速度场或 CFD 解；动画用于展示结构路径，不代表测得或患者特异的真实流速，也不能用于个人诊疗。
    </p>
    <p class="flow-source">
      <a :href="modelManifest.asset.sourceRepo" target="_blank" rel="noreferrer">查看 Human Reference Atlas 模型来源</a>
      · <a :href="modelManifest.asset.licenseUrl" target="_blank" rel="noreferrer">CC BY 4.0 许可</a>
      · 路径文件 SHA-256 {{ flowManifest.routes.sha256.slice(0, 12) }}…
    </p>
  </section>
</template>

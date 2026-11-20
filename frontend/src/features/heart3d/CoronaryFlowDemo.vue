<script setup lang="ts">
import { computed } from 'vue'
import cfdManifest from '../../../../data/assets/coronary_cfd_asset_manifest.json'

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

const cycleDuration = cfdManifest.simulation.cycleDurationSeconds
const trajectoryCount = cfdManifest.pathlines.trajectoryCount
const progress = computed(() => Math.min(Math.max(props.timeSeconds / cycleDuration, 0), 1))
const speedOptions = [0.5, 1, 2]
</script>

<template>
  <section class="coronary-flow-demo scene-step-panel" aria-label="公开冠脉 CFD 血流控制">
    <div class="flow-demo-heading">
      <p class="eyebrow">VMR · FSI 时变速度场</p>
      <h2>公开 CFD 冠脉流场</h2>
      <p>播放由求解器速度数据积分出的血流粒子轨迹，几何与轨迹来自同一份体网格。</p>
    </div>

    <div class="flow-demo-current" aria-live="polite">
      <p class="eyebrow">{{ ready ? '正在模型内回放' : '正在载入真实 CFD 数据' }}</p>
      <h3>时变血流粒子</h3>
      <p>当前流场窗口 {{ timeSeconds.toFixed(3) }} / {{ cycleDuration.toFixed(3) }} 秒 · {{ trajectoryCount }} 条积分轨迹</p>
    </div>
    <div
      class="flow-cycle-track"
      role="progressbar"
      aria-label="当前速度场时间窗口进度"
      :aria-valuemin="0"
      :aria-valuemax="100"
      :aria-valuenow="Math.round(progress * 100)"
    >
      <span :style="{ width: `${progress * 100}%` }"></span>
    </div>

    <div class="topic-step-controls flow-demo-controls">
      <button class="secondary-button" type="button" :disabled="!ready" @click="emit('togglePlayback')">
        {{ playing ? '暂停血流' : '播放血流' }}
      </button>
      <button class="secondary-button" type="button" :disabled="!ready" @click="emit('reset')">重置周期</button>
    </div>
    <div class="flow-speed-controls" role="group" aria-label="血流动画播放速度">
      <span>播放速度</span>
      <button
        v-for="option in speedOptions"
        :key="option"
        type="button"
        :aria-pressed="speed === option"
        @click="emit('speedChange', option)"
      >{{ option }}×</button>
    </div>

    <dl class="flow-cfd-stats">
      <div><dt>源数据</dt><dd>{{ cfdManifest.caseId }} · {{ cfdManifest.simulation.kind }}</dd></div>
      <div><dt>速度快照</dt><dd>{{ cfdManifest.simulation.velocitySnapshots }} 帧 · 相隔 {{ cfdManifest.simulation.snapshotSpacingSeconds.toFixed(3) }} 秒</dd></div>
      <div><dt>积分步长</dt><dd>{{ cfdManifest.pathlines.integrationStepSeconds.toFixed(6) }} 秒 · 中点 RK2</dd></div>
      <div><dt>计算网格</dt><dd>{{ cfdManifest.source.sourcePoints.toLocaleString() }} 点 · {{ cfdManifest.source.sourceTetrahedra.toLocaleString() }} 四面体</dd></div>
    </dl>

    <p class="flow-case-note">
      VMR 将此病例标注为川崎病相关冠状动脉瘤研究案例；当前显示主动脉根部与冠脉流体域，不包含心腔，也不代表 HRA 整心模型。
    </p>
    <p class="flow-demo-boundary" role="note">
      粒子轨迹由公开时变 CFD/FSI 速度场预先积分后回放，{{ cycleDuration.toFixed(3) }} 秒速度窗口循环播放；边界保持源网格参考形态，不显示壁面形变。浏览器不运行求解器。仅供知识学习和医学讲解，不能用于个人诊断、分诊或治疗决策。
    </p>
    <p class="flow-cfd-source">
      <a :href="cfdManifest.source.caseUrl" target="_blank" rel="noreferrer">查看 VMR 病例资料</a>
      · <a :href="cfdManifest.source.licenseUrl" target="_blank" rel="noreferrer">许可与版权</a>
    </p>
  </section>
</template>

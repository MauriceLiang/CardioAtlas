<script setup lang="ts">
import { computed } from 'vue'
import { ElPopover } from 'element-plus'
import { InfoFilled } from '@element-plus/icons-vue'
import flowManifest from '../../../../data/assets/hra_heart_flow_manifest.json'
import { referencePhaseIds } from '../../lib/flowReference'
import type { CoronaryFlowState } from '../../lib/coronaryFlow'
import modelManifest from '../../../../data/assets/model_asset_manifest.json'

type FlowMode = 'whole' | 'coronary'
const props = defineProps<{
  mode: FlowMode
  phaseId: string
  playing: boolean
  timeSeconds: number
  speed: number
  ready: boolean
  coronaryFlow: CoronaryFlowState
  comparisonApplicable: boolean
}>()
const emit = defineEmits<{
  togglePlayback: []
  reset: []
  speedChange: [speed: number]
}>()

const speedOptions = [0.5, 1, 2]
const allPhases = flowManifest.routes.phases
const phase = computed(() => allPhases.find((item) => item.phaseId === props.phaseId && item.mode === props.mode)
  || allPhases.find((item) => item.mode === props.mode))
const progress = computed(() => Math.min(Math.max(props.timeSeconds / flowManifest.routes.animationDurationSeconds, 0), 1))
const referencePhases = computed(() => {
  if (!phase.value) return []
  return referencePhaseIds(phase.value.phaseId)
    .map((id) => allPhases.find((item) => item.phaseId === id))
    .filter((item): item is typeof allPhases[number] => Boolean(item))
})
const hasAnimatedRoutes = computed(() => Boolean(phase.value?.routes.length) || referencePhases.value.length > 0)
const usesReferenceFlow = computed(() => Boolean(phase.value && !phase.value.routes.length && referencePhases.value.length))
const coronaryFlowLabel = computed(() => ({
  normal: '正常血流',
  obstructed: '冠状动脉阻塞',
  compare: '并排对比',
})[props.coronaryFlow])
</script>

<template>
  <section class="heart-flow-demo scene-step-panel" aria-label="心脏全循环与冠脉血流演示">
    <div class="flow-demo-heading">
      <h2>心脏血液循环</h2>
      <p>沿当前 3D 心脏与血管网格逐段演示；肺部、全身组织和心肌微循环作为模型外环节讲解。</p>
    </div>

    <article v-if="phase" class="flow-route-card" aria-live="polite">
      <h3>{{ phase.title }}</h3>
      <div class="flow-phase-heading">
        <span class="flow-phase-meta">{{ phase.oxygenation }}</span>
        <span class="flow-color-key" :style="{ '--flow-color': phase.color }" aria-hidden="true"></span>
      </div>
      <p class="flow-phase-summary">{{ phase.summary }}</p>
      <ol v-if="phase.routes.length" class="flow-route-list" aria-label="当前阶段的模型内血流路径">
        <li v-for="route in phase.routes" :key="route.routeId">
          <span class="flow-arrow" :style="{ color: phase.color }" aria-hidden="true">●</span>
          <strong>{{ route.label }}</strong>
        </li>
      </ol>
      <p v-else class="flow-off-model">本阶段发生在当前心脏模型范围之外，不绘制虚构的血管连线。画布以相邻模型内路径作位置参考，不代表本阶段本身。</p>
      <p class="flow-phase-boundary">{{ phase.boundary }}</p>
    </article>

    <section v-if="comparisonApplicable" class="coronary-compare-panel" aria-labelledby="coronary-compare-title">
      <header class="coronary-compare-heading">
        <h3 id="coronary-compare-title">正常血流与冠状动脉阻塞</h3>
        <span class="coronary-compare-current">{{ coronaryFlowLabel }}</span>
      </header>
      <p class="coronary-compare-intro">同一段左前降支在两种状态下的对比。左前降支是冠状动脉粥样硬化常见的受累分支之一。</p>

      <div class="coronary-compare-columns">
        <article class="coronary-state-card" :data-active="coronaryFlow !== 'obstructed'">
          <h4>正常血流</h4>
          <dl>
            <div><dt>血管通路</dt><dd>冠状动脉通畅</dd></div>
            <div><dt>血流</dt><dd>连续，足以满足当时心肌需要</dd></div>
            <div><dt>心肌供血</dt><dd>与心肌需要相匹配</dd></div>
          </dl>
        </article>
        <article class="coronary-state-card" :data-active="coronaryFlow !== 'normal'">
          <h4>冠状动脉阻塞</h4>
          <dl>
            <div><dt>血管通路</dt><dd>粥样硬化斑块使管腔变窄</dd></div>
            <div><dt>血流</dt><dd>狭窄处及下游血流受限</dd></div>
            <div><dt>心肌供血</dt><dd>运动或情绪激动时可能不足</dd></div>
          </dl>
        </article>
      </div>

      <figure class="coronary-lumen-figure">
        <svg viewBox="0 0 400 130" role="img" aria-label="冠状动脉横截面示意：正常管腔与斑块导致管腔变窄的对比">
          <g class="lumen-sample" transform="translate(104 50)">
            <circle r="40" class="lumen-wall" />
            <circle r="25" class="lumen-blood" />
            <text y="62">正常管腔</text>
          </g>
          <g class="lumen-sample" transform="translate(296 50)">
            <circle r="40" class="lumen-wall" />
            <circle r="30" class="lumen-plaque" />
            <circle r="13" class="lumen-blood" />
            <text y="62">斑块使管腔变窄</text>
          </g>
          <text class="lumen-note" x="200" y="124" text-anchor="middle">横截面示意，不按比例</text>
        </svg>
      </figure>

      <p class="coronary-compare-note">斑块破裂并形成血栓时，可能阻塞血流并导致急性冠脉综合征。症状因人而异，不能据此自我诊断。</p>
      <p class="coronary-compare-boundary">并排对比与粒子运动只表示方向与相对多少，不是实测血流、狭窄百分比、心肌缺血定量或个人诊断。</p>
      <p class="coronary-compare-source">
        参考：<a href="https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes" target="_blank" rel="noreferrer">NHLBI 冠心病病因</a>
        · <a href="https://www.ncbi.nlm.nih.gov/books/NBK482413/" target="_blank" rel="noreferrer">NCBI 冠状循环</a>
        · <a href="https://medlineplus.gov/coronaryarterydisease.html" target="_blank" rel="noreferrer">MedlinePlus 冠心病</a>
      </p>
    </section>

    <div v-if="hasAnimatedRoutes" class="flow-demo-current" aria-live="polite">
      <h3>{{ playing ? (usesReferenceFlow ? '粒子沿相邻模型内路径前进（位置参考）' : '粒子沿各条标示路径前进') : '动画已暂停' }}</h3>
      <p class="flow-ready-status">{{ ready ? '路径已叠加到当前 HRA 模型' : '正在载入 HRA 模型与路径' }}</p>
      <p class="flow-time-label">动画时间 {{ timeSeconds.toFixed(1) }} / {{ flowManifest.routes.animationDurationSeconds.toFixed(1) }} 秒</p>
      <p>本动画只表达方向，不代表流量比例、速度或心动周期。</p>
      <div
        class="flow-cycle-track"
        role="progressbar"
        aria-label="当前路径动画进度"
        :aria-valuemin="0"
        :aria-valuemax="100"
        :aria-valuenow="Math.round(progress * 100)"
      >
        <span :style="{ width: `${progress * 100}%`, background: `linear-gradient(90deg, ${phase?.color || '#ff716b'}, #fff0c4)` }"></span>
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
    </div>
    <p v-if="!hasAnimatedRoutes" class="flow-demo-current flow-off-model" role="status">
      当前为模型外生理环节。可使用上方步骤切换继续观看模型内路径。
    </p>

    <p class="flow-demo-boundary" role="note">
      血管路线贴合 HRA 源网格表面；心腔和瓣膜连接处采用几何中心引导的方向示意线，未做腔内中心线验证。源模型没有可验证的血管管腔分割，因此动画不表示管腔内实测血流或 CFD，也不模拟冠脉舒张期灌注差异。
    </p>
    <ElPopover
      placement="top-end"
      trigger="click"
      :width="420"
      :show-arrow="true"
      :teleported="true"
      popper-class="flow-sources-popover"
    >
      <template #reference>
        <button class="flow-source-trigger" type="button" aria-label="查看资料来源" title="查看资料来源">
          <InfoFilled aria-hidden="true" />
        </button>
      </template>
      <div class="flow-source-popover-content">
        <h3>资料来源</h3>
        <ul class="flow-source-list" aria-label="医学内容参考来源">
          <li v-for="source in flowManifest.routes.references" :key="source.url">
            <a :href="source.url" target="_blank" rel="noreferrer">{{ source.title }}</a>
          </li>
          <li>
            <a :href="modelManifest.asset.sourceRepo" target="_blank" rel="noreferrer">HRA 模型来源</a>
            <span>CC BY 4.0</span>
          </li>
        </ul>
      </div>
    </ElPopover>
  </section>
</template>

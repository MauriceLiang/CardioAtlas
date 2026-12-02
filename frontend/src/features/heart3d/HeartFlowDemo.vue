<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElPopover } from 'element-plus'
import { InfoFilled } from '@element-plus/icons-vue'
import flowManifest from '../../../../data/assets/hra_heart_flow_manifest.json'
import { referencePhaseIds } from '../../lib/flowReference'
import type { BlockagePoint } from '../../lib/coronaryBlockage'
import modelManifest from '../../../../data/assets/model_asset_manifest.json'

type FlowMode = 'whole' | 'coronary'
const props = defineProps<{
  mode: FlowMode
  phaseId: string
  playing: boolean
  timeSeconds: number
  speed: number
  ready: boolean
  blockageMode: boolean
  blockagePoints: BlockagePoint[]
  blockageNotice: string
}>()
const emit = defineEmits<{
  togglePlayback: []
  reset: []
  speedChange: [speed: number]
  toggleBlockageMode: []
  removeBlockage: [id: string]
  clearBlockages: []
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
const stenosisStepIndex = ref(0)
const stenosisSteps = [
  { id: 'healthy', label: '通畅血管', title: '冠状动脉为心肌供血', description: '冠状动脉把含氧血和营养物质送到心肌。此处显示的是一般解剖原理。' },
  { id: 'plaque', label: '斑块形成', title: '斑块可在动脉壁内累积', description: '动脉粥样硬化斑块可在血管壁内累积；图中不表示患者的病灶大小、位置或成分。' },
  { id: 'narrowed', label: '管腔变窄', title: '斑块可使管腔变窄', description: '斑块增大可能使冠状动脉通道变窄；本示意不提供狭窄百分比。' },
  { id: 'reduced_supply', label: '供血可能减少', title: '冠脉狭窄可能影响心肌供血', description: '冠状动脉变窄可能降低流向心肌的血流；此图不表示具体流量或个人病情。' },
]
const stenosisStep = computed(() => stenosisSteps[stenosisStepIndex.value])
const stenosisDepth = computed(() => [0, 7, 14, 19][stenosisStepIndex.value])
const stenosisLumenPath = computed(() => {
  const top = 52 + stenosisDepth.value
  const bottom = 98 - stenosisDepth.value
  return `M 20 52 H 145 C 172 52 182 ${top} 210 ${top} C 238 ${top} 248 52 275 52 H 400 V 98 H 275 C 248 98 238 ${bottom} 210 ${bottom} C 182 ${bottom} 172 98 145 98 H 20 Z`
})
const stenosisPlaqueRadius = computed(() => stenosisStepIndex.value === 0 ? 0 : 18 + stenosisStepIndex.value * 5)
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

    <section class="coronary-blockage-panel" aria-labelledby="coronary-blockage-title">
      <header class="coronary-blockage-heading">
        <h3 id="coronary-blockage-title">斑块与冠心病</h3>
        <button v-if="blockagePoints.length" class="text-action" type="button" @click="emit('clearBlockages')">清除全部</button>
      </header>
      <p>冠状动脉内的斑块累积是冠心病的主要原因之一。斑块使管腔变窄，可能减少心肌供血；斑块破裂并形成血栓可能阻塞血流，导致急性冠脉综合征。</p>
      <div class="coronary-blockage-actions">
        <button
          class="secondary-button"
          type="button"
          :aria-pressed="blockageMode"
          @click="emit('toggleBlockageMode')"
        >{{ blockageMode ? '退出斑块标记' : '添加斑块点' }}</button>
        <span>{{ blockagePoints.length }} 个示意点</span>
      </div>
      <p v-if="blockageMode" class="coronary-blockage-instruction">在 3D 模型上点击冠状动脉分支添加示意点。</p>
      <p v-if="blockageNotice" class="coronary-blockage-notice" role="status">{{ blockageNotice }}</p>
      <ul v-if="blockagePoints.length" class="coronary-blockage-list" aria-label="已添加的斑块示意点">
        <li v-for="point in blockagePoints" :key="point.id">
          <span>{{ point.label }}</span>
          <button type="button" :aria-label="`移除${point.label}的斑块示意点`" @click="emit('removeBlockage', point.id)">移除</button>
        </li>
      </ul>
      <p class="coronary-blockage-boundary">这些点由你手动放置，仅用于教学，不是影像、狭窄百分比、流量计算或个人诊断。</p>
      <p class="coronary-blockage-source">
        参考：<a href="https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes" target="_blank" rel="noreferrer">NHLBI 冠心病病因</a>
        · <a href="https://medlineplus.gov/coronaryarterydisease.html" target="_blank" rel="noreferrer">MedlinePlus 冠心病</a>
      </p>
    </section>

    <section v-if="mode === 'coronary' && phase?.phaseId === 'coronary-arterial-supply'" class="coronary-stenosis-panel" aria-label="冠状动脉狭窄原理示意">
      <div class="stenosis-panel-heading">
        <h3>斑块可能影响冠状动脉供血</h3>
      </div>
      <ol class="scene-step-list" aria-label="冠脉狭窄原理步骤">
        <li v-for="(item, index) in stenosisSteps" :key="item.id">
          <button
            type="button"
            :aria-current="stenosisStepIndex === index ? 'step' : undefined"
            @click="stenosisStepIndex = index"
          >{{ String(index + 1).padStart(2, '0') }} {{ item.label }}</button>
        </li>
      </ol>
      <figure class="stenosis-diagram flow-stenosis-diagram" :data-step="stenosisStep.id" aria-live="polite">
        <svg viewBox="0 0 420 150" role="img" :aria-label="`${stenosisStep.title}，冠状动脉纵向剖面原理示意`">
          <defs>
            <marker id="stenosis-flow-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="#a53d38" />
            </marker>
          </defs>
          <path class="diagram-vessel-wall" d="M 20 24 H 400 V 126 H 20 Q 10 126 10 116 V 34 Q 10 24 20 24 Z" />
          <path class="diagram-lumen" :d="stenosisLumenPath" />
          <g v-if="stenosisStepIndex > 0" class="diagram-plaque">
            <ellipse cx="210" :cy="52 + stenosisDepth / 2" :rx="stenosisPlaqueRadius" :ry="stenosisDepth / 2 + 3" />
            <ellipse cx="210" :cy="98 - stenosisDepth / 2" :rx="stenosisPlaqueRadius" :ry="stenosisDepth / 2 + 3" />
          </g>
          <g class="diagram-flow" :class="{ 'diagram-flow-limited': stenosisStepIndex === 3 }">
            <path d="M 34 75 H 382" marker-end="url(#stenosis-flow-arrow)" />
          </g>
          <text class="diagram-label" x="24" y="18">冠状动脉纵向剖面 · 原理示意</text>
          <text class="diagram-footnote" x="24" y="144">血流方向 →　管腔变化不按比例</text>
        </svg>
        <figcaption><strong>{{ stenosisStep.title }}</strong>：{{ stenosisStep.description }}</figcaption>
      </figure>
      <p class="stenosis-model-boundary" role="note">这是独立的概念剖面，不叠加到 3D HRA 心脏上；不代表真实病灶、狭窄比例、定量供血或流体仿真。</p>
      <p class="stenosis-model-boundary">斑块与供血影响的概述：<a href="https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes" target="_blank" rel="noreferrer">NHLBI 冠心病病因与预防</a></p>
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

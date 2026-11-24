<script setup lang="ts">
import { computed } from 'vue'
import flowManifest from '../../../../data/assets/hra_heart_flow_manifest.json'

type FlowMode = 'whole' | 'coronary'
const props = defineProps<{ mode: FlowMode; phaseId: string }>()
const emit = defineEmits<{
  modeChange: [mode: FlowMode]
  phaseChange: [phaseId: string]
}>()

const phases = computed(() => flowManifest.routes.phases.filter((phase) => phase.mode === props.mode))
const modeOptions: { value: FlowMode; label: string }[] = [
  { value: 'whole', label: '全心循环' },
  { value: 'coronary', label: '冠脉循环' },
]
</script>

<template>
  <aside class="flow-navigation" aria-label="血流演示步骤">
    <header class="flow-navigation-heading">
      <h1>血流演示</h1>
      <p>沿 HRA 参考模型查看心脏循环路径与模型外环节。</p>
    </header>

    <section class="flow-navigation-group" aria-labelledby="flow-mode-heading">
      <h2 id="flow-mode-heading">演示内容</h2>
      <div class="flow-mode-switch" role="group" aria-label="血流学习内容">
        <button
          v-for="option in modeOptions"
          :key="option.value"
          type="button"
          :aria-pressed="mode === option.value"
          @click="emit('modeChange', option.value)"
        >{{ option.label }}</button>
      </div>
    </section>

    <nav class="flow-navigation-group flow-phase-navigation" aria-label="血流讲解步骤">
      <h2>{{ mode === 'whole' ? '全心循环阶段' : '冠脉循环阶段' }}</h2>
      <ol class="flow-phase-nav">
        <li v-for="item in phases" :key="item.phaseId">
          <button
            type="button"
            :aria-current="phaseId === item.phaseId ? 'step' : undefined"
            @click="emit('phaseChange', item.phaseId)"
          >
            <span>{{ String(item.step).padStart(2, '0') }}</span>
            <strong>{{ item.title }}</strong>
          </button>
        </li>
      </ol>
    </nav>

    <p class="flow-navigation-note" role="note">肺部、全身组织和心肌微循环不在此心脏模型中，相关阶段只作文字说明。</p>
  </aside>
</template>

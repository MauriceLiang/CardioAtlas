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
  { value: 'coronary', label: '冠脉循环' },
  { value: 'whole', label: '正常循环背景' },
]
</script>

<template>
  <aside class="flow-navigation" aria-label="血流演示步骤">
    <header class="flow-navigation-heading">
      <h1>血流演示</h1>
      <p>以冠脉阻塞情形对比为主；正常循环作为背景，帮助理解冠脉血的来源与回流。</p>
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
      <h2>{{ mode === 'whole' ? '背景循环阶段' : '冠脉循环阶段' }}</h2>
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

    <p class="flow-navigation-note" role="note">正常循环背景全部使用模型内路径；心肌微循环为模型外环节，画布以相邻路径作位置参考。</p>
  </aside>
</template>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { exploreCanvasSettled, exploreFlight, exploreTarget, finishExploreFlight, markExploreFlightLanded } from '../lib/exploreFlight'

const route = useRoute()
const frameEl = ref<HTMLImageElement | null>(null)
let moveAnimation: Animation | null = null
let fadeAnimation: Animation | null = null
let safetyTimer: number | null = null
let waitingForCanvas = false
let destroyed = false

function clearSafety() {
  if (safetyTimer !== null) {
    clearTimeout(safetyTimer)
    safetyTimer = null
  }
}

function runFade() {
  waitingForCanvas = false
  const element = frameEl.value
  if (!element || destroyed) return
  fadeAnimation = element.animate(
    [{ opacity: 1 }, { opacity: 0 }],
    { duration: 620, easing: 'ease', fill: 'forwards' },
  )
  fadeAnimation.finished
    .then(() => { if (!destroyed) finishExploreFlight() })
    .catch(() => {})
}

async function runMove(target: { x: number; y: number; width: number; height: number }) {
  await nextTick()
  const element = frameEl.value
  const state = exploreFlight.value
  if (!element || !state || destroyed) return
  const from = state.rect
  moveAnimation?.cancel()
  moveAnimation = element.animate(
    [
      {
        left: `${from.x}px`,
        top: `${from.y}px`,
        width: `${from.width}px`,
        height: `${from.height}px`,
        borderRadius: state.radius,
        offset: 0,
      },
      {
        left: `${target.x}px`,
        top: `${target.y}px`,
        width: `${target.width}px`,
        height: `${target.height}px`,
        borderRadius: '0',
        offset: 1,
      },
    ],
    { duration: 900, easing: 'cubic-bezier(.22, .61, .36, 1)', fill: 'forwards' },
  )
  await moveAnimation.finished.catch(() => {})
  if (destroyed || !exploreFlight.value) return
  markExploreFlightLanded()
  if (exploreCanvasSettled.value) runFade()
  else waitingForCanvas = true
}

watch(exploreTarget, (target) => {
  if (target) void runMove(target)
})

watch(exploreCanvasSettled, (settled) => {
  if (settled && waitingForCanvas) runFade()
})

watch(exploreFlight, (state) => {
  clearSafety()
  if (!state) return
  safetyTimer = window.setTimeout(() => {
    if (!exploreTarget.value) finishExploreFlight()
  }, 4000)
})

watch(() => route.path, (path) => {
  if (exploreFlight.value && path !== '/explore') finishExploreFlight()
})

onBeforeUnmount(() => {
  destroyed = true
  clearSafety()
  moveAnimation?.cancel()
  fadeAnimation?.cancel()
})
</script>

<template>
  <Teleport to="body">
    <img
      v-if="exploreFlight"
      ref="frameEl"
      class="explore-flight"
      :src="exploreFlight.frame"
      :style="{
        left: `${exploreFlight.rect.x}px`,
        top: `${exploreFlight.rect.y}px`,
        width: `${exploreFlight.rect.width}px`,
        height: `${exploreFlight.rect.height}px`,
        borderRadius: exploreFlight.radius,
      }"
      alt=""
      aria-hidden="true"
    />
  </Teleport>
</template>

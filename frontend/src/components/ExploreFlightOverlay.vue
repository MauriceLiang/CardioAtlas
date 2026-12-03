<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { exploreCanvasSettled, exploreFlight, exploreTarget, finishExploreFlight, markExploreFlightLanded } from '../lib/exploreFlight'

const route = useRoute()
const frameEl = ref<HTMLImageElement | null>(null)
const TARGET_TIMEOUT_MS = 4000
const HANDOFF_TIMEOUT_MS = 8000
let generation = 0
let moveAnimation: Animation | null = null
let fadeAnimation: Animation | null = null
let safetyTimer: number | null = null
let handoffTimer: number | null = null
let waitingForCanvas = false
let destroyed = false

function clearSafety() {
  if (safetyTimer !== null) {
    clearTimeout(safetyTimer)
    safetyTimer = null
  }
}

function clearHandoff() {
  if (handoffTimer !== null) {
    clearTimeout(handoffTimer)
    handoffTimer = null
  }
}

function resetFlightWork() {
  clearSafety()
  clearHandoff()
  waitingForCanvas = false
  moveAnimation?.cancel()
  moveAnimation = null
  fadeAnimation?.cancel()
  fadeAnimation = null
}

function runFade(token: number) {
  if (destroyed || token !== generation || !exploreFlight.value) return
  waitingForCanvas = false
  clearHandoff()
  const element = frameEl.value
  if (!element || fadeAnimation) return
  fadeAnimation = element.animate(
    [{ opacity: 1 }, { opacity: 0 }],
    { duration: 620, easing: 'ease', fill: 'forwards' },
  )
  fadeAnimation.finished
    .then(() => {
      if (!destroyed && token === generation) finishExploreFlight()
    })
    .catch(() => {})
}

async function runMove(target: { x: number; y: number; width: number; height: number }, token: number) {
  await nextTick()
  const element = frameEl.value
  const state = exploreFlight.value
  if (!element || !state || destroyed || token !== generation) return
  const from = state.rect
  const animation = element.animate(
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
  moveAnimation = animation
  await animation.finished.catch(() => {})
  if (destroyed || token !== generation || !exploreFlight.value) return
  markExploreFlightLanded()
  if (exploreCanvasSettled.value) {
    runFade(token)
    return
  }
  waitingForCanvas = true
  handoffTimer = window.setTimeout(() => {
    if (token === generation) finishExploreFlight()
  }, HANDOFF_TIMEOUT_MS)
}

watch(exploreTarget, (target) => {
  if (target) void runMove(target, generation)
})

watch(exploreCanvasSettled, (settled) => {
  if (settled && waitingForCanvas) runFade(generation)
})

watch(exploreFlight, (state) => {
  generation += 1
  resetFlightWork()
  if (!state) return
  safetyTimer = window.setTimeout(() => {
    if (!exploreTarget.value) finishExploreFlight()
  }, TARGET_TIMEOUT_MS)
})

watch(() => route.path, (path) => {
  if (exploreFlight.value && path !== '/explore') finishExploreFlight()
})

function handleResize() {
  if (exploreFlight.value) finishExploreFlight()
}

onMounted(() => window.addEventListener('resize', handleResize))
onBeforeUnmount(() => {
  destroyed = true
  window.removeEventListener('resize', handleResize)
  resetFlightWork()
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

<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  completeExploreFlightMorph,
  exploreCanvasSettled,
  exploreFlight,
  exploreTarget,
  finishExploreFlight,
  markExploreFlightLanded,
  skipExploreFlightMorph,
} from '../lib/exploreFlight'

const route = useRoute()
const frameEl = ref<HTMLImageElement | null>(null)
const replacementEl = ref<HTMLImageElement | null>(null)
const TARGET_TIMEOUT_MS = 4000
const RETURN_MODEL_TIMEOUT_MS = 12000
const HANDOFF_TIMEOUT_MS = 8000
let generation = 0
let moveAnimation: Animation | null = null
let fadeAnimation: Animation | null = null
let morphAnimations: Animation[] = []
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
  for (const animation of morphAnimations) animation.cancel()
  morphAnimations = []
}

async function runMorph(token: number) {
  await nextTick()
  const source = frameEl.value
  const replacement = replacementEl.value
  if (destroyed || token !== generation || !exploreFlight.value?.replacementFrame) return
  if (!source || !replacement) {
    completeExploreFlightMorph()
    return
  }
  try {
    await replacement.decode()
  } catch {
    if (!destroyed && token === generation && exploreFlight.value?.replacementFrame) {
      skipExploreFlightMorph()
    }
    return
  }
  if (destroyed || token !== generation || !exploreFlight.value?.replacementFrame) return
  if (replacement.naturalWidth <= 0 || replacement.naturalHeight <= 0) {
    skipExploreFlightMorph()
    return
  }

  const outgoing = source.animate(
    [{ opacity: 1 }, { opacity: 0 }],
    { duration: 240, easing: 'ease-in-out', fill: 'forwards' },
  )
  const incoming = replacement.animate(
    [{ opacity: 0 }, { opacity: 1 }],
    { duration: 240, easing: 'ease-in-out', fill: 'forwards' },
  )
  morphAnimations = [outgoing, incoming]
  await Promise.all(morphAnimations.map((animation) => animation.finished.catch(() => undefined)))
  if (destroyed || token !== generation || !exploreFlight.value?.replacementFrame) return
  for (const animation of morphAnimations) animation.cancel()
  morphAnimations = []
  completeExploreFlightMorph()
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
  const scaleX = target.width / from.width
  const scaleY = target.height / from.height
  const translateX = target.x - from.x
  const translateY = target.y - from.y
  const animation = element.animate(
    [
      {
        transform: 'translate3d(0, 0, 0) scale(1, 1)',
      },
      {
        transform: `translate3d(${translateX}px, ${translateY}px, 0) scale(${scaleX}, ${scaleY})`,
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

watch(() => exploreFlight.value?.replacementFrame, (frame) => {
  if (frame) void runMorph(generation)
})

watch(exploreCanvasSettled, (settled) => {
  if (settled && waitingForCanvas) runFade(generation)
})

watch(() => exploreFlight.value?.id, (flightId) => {
  generation += 1
  resetFlightWork()
  if (flightId === undefined) return
  const timeout = exploreFlight.value?.direction === 'explore-to-home'
    ? RETURN_MODEL_TIMEOUT_MS
    : TARGET_TIMEOUT_MS
  safetyTimer = window.setTimeout(() => {
    if (exploreFlight.value?.id === flightId && !exploreTarget.value) finishExploreFlight()
  }, timeout)
})

watch(() => route.path, (path) => {
  if (exploreFlight.value && path !== '/explore' && path !== '/') finishExploreFlight()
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
    <img
      v-if="exploreFlight?.replacementFrame"
      ref="replacementEl"
      class="explore-flight explore-flight-replacement"
      :src="exploreFlight.replacementFrame"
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

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { onBeforeRouteLeave, RouterLink } from 'vue-router'
import HeartCanvas from '../features/heart3d/HeartCanvas.vue'
import {
  exploreCanvasSettled,
  exploreFlight,
  exploreFlightLanded,
  finishExploreFlight,
  markExploreCanvasSettled,
  morphExploreFlightFrame,
  setExploreTarget,
  startExploreFlight,
} from '../lib/exploreFlight'
import type { FlightRect } from '../lib/exploreFlight'

const homeShowcaseMode = 'showcase' as const
const showcase = ref<InstanceType<typeof HeartCanvas> | null>(null)
const stage = ref<HTMLElement | null>(null)
const returningFromExplore = computed(() => exploreFlight.value?.direction === 'explore-to-home')
const returnModelChanged = ref(false)
const homeFlightTarget = ref<FlightRect | null>(null)
const returnHandoffReady = computed(() =>
  returningFromExplore.value && exploreFlightLanded.value && exploreCanvasSettled.value,
)

function setHomeFlightTarget(flightId = exploreFlight.value?.id): Promise<FlightRect | null> {
  if (!flightId || exploreFlight.value?.id !== flightId || exploreFlight.value?.direction !== 'explore-to-home') {
    return Promise.resolve(null)
  }
  return new Promise((resolve) => {
    requestAnimationFrame(() => {
      if (exploreFlight.value?.id !== flightId || exploreFlight.value?.direction !== 'explore-to-home') {
        resolve(null)
        return
      }
      const rect = stage.value?.getBoundingClientRect()
      if (!rect || rect.width <= 0 || rect.height <= 0) {
        finishExploreFlight()
        resolve(null)
        return
      }
      const target = { x: rect.x, y: rect.y, width: rect.width, height: rect.height }
      homeFlightTarget.value = target
      resolve(target)
    })
  })
}

async function onShowcaseReady() {
  const flightId = exploreFlight.value?.id
  if (!flightId || !returningFromExplore.value) return
  const target = homeFlightTarget.value || await setHomeFlightTarget(flightId)
  if (!target || exploreFlight.value?.id !== flightId) return
  markExploreCanvasSettled()
  const frame = await showcase.value?.captureFrame()
  if (exploreFlight.value?.id !== flightId) {
    if (frame?.startsWith('blob:')) URL.revokeObjectURL(frame)
    return
  }
  if (frame) await morphExploreFlightFrame(frame)
  if (exploreFlight.value?.id !== flightId) return
  returnModelChanged.value = true
  setExploreTarget(target)
}

function onShowcaseError() {
  const flightId = exploreFlight.value?.id
  if (!flightId || !returningFromExplore.value) return
  markExploreCanvasSettled()
  returnModelChanged.value = true
  const target = homeFlightTarget.value
  if (target) setExploreTarget(target)
  else {
    void setHomeFlightTarget(flightId).then((resolved) => {
      if (resolved && exploreFlight.value?.id === flightId) setExploreTarget(resolved)
    })
  }
}

onMounted(() => { void setHomeFlightTarget() })

onBeforeRouteLeave(async (to) => {
  if (to.path !== '/explore' || exploreFlight.value) return
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const narrow = window.matchMedia('(max-width: 760px)').matches
  if (reduced || narrow) return

  const rect = stage.value?.getBoundingClientRect()
  if (
    !rect || rect.width <= 0 || rect.height <= 0 ||
    rect.bottom <= 0 || rect.top >= window.innerHeight ||
    rect.right <= 0 || rect.left >= window.innerWidth
  ) return

  const frame = await showcase.value?.captureFrame()
  if (!frame) return
  if (exploreFlight.value) {
    if (frame.startsWith('blob:')) URL.revokeObjectURL(frame)
    return
  }

  startExploreFlight({
    frame,
    rect: { x: rect.x, y: rect.y, width: rect.width, height: rect.height },
    radius: '0px',
    direction: 'home-to-explore',
  })
  const image = new Image()
  image.src = frame
  await Promise.race([
    image.decode().catch(() => {}),
    new Promise((resolve) => { window.setTimeout(resolve, 60) }),
  ])
})
</script>

<template>
  <section class="home-view" :class="{ 'is-returning': returningFromExplore, 'is-model-swapped': returnModelChanged, 'is-handoff-ready': returnHandoffReady }">
    <section class="home-hero">
      <div class="home-copy">
        <h1>探索心脏，<br />认识冠心病。</h1>
        <p class="lead">从三维心脏解剖到冠状动脉血流，直观理解心脏结构、生理功能与冠心病的发生机制。</p>
        <div class="home-actions">
          <RouterLink class="primary-link" to="/explore">
            开始探索 <span aria-hidden="true">→</span>
          </RouterLink>
          <RouterLink class="secondary-link" to="/atlas">医学百科</RouterLink>
        </div>
      </div>

      <section class="home-showcase" aria-labelledby="home-heart-heading">
        <h2 id="home-heart-heading" class="visually-hidden">写实心脏模型</h2>
        <div ref="stage" class="home-heart-stage">
          <HeartCanvas
            ref="showcase"
            :mode="homeShowcaseMode"
            :entity-id="null"
            hide-credit
            @asset-ready="onShowcaseReady"
            @asset-error="onShowcaseError"
          />
        </div>
        <p class="home-model-disclaimer">医学教育用途，不作为临床诊断依据。</p>
      </section>
    </section>
  </section>
</template>

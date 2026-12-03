<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink } from 'vue-router'
import HeartCanvas from '../features/heart3d/HeartCanvas.vue'
import { exploreFlight, finishExploreFlight, startExploreFlight } from '../lib/exploreFlight'

const homeShowcaseMode = 'showcase' as const
const showcase = ref<InstanceType<typeof HeartCanvas> | null>(null)
const stage = ref<HTMLElement | null>(null)

async function startExplore(event: MouseEvent, navigate: (event?: MouseEvent) => Promise<unknown>) {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const narrow = window.matchMedia('(max-width: 760px)').matches
  if (!reduced && !narrow && !exploreFlight.value) {
    const element = stage.value
    const rect = element?.getBoundingClientRect()
    const frame = showcase.value?.captureFrame()
    if (
      frame && rect &&
      rect.width > 0 && rect.height > 0 &&
      rect.bottom > 0 && rect.top < window.innerHeight &&
      rect.right > 0 && rect.left < window.innerWidth
    ) {
      startExploreFlight({
        frame,
        rect: { x: rect.x, y: rect.y, width: rect.width, height: rect.height },
        radius: '0px',
      })
      const image = new Image()
      image.src = frame
      await Promise.race([
        image.decode().catch(() => {}),
        new Promise((resolve) => { window.setTimeout(resolve, 60) }),
      ])
    }
  }
  const result = navigate()
  void Promise.resolve(result).catch(() => finishExploreFlight())
}
</script>

<template>
  <section class="home-view">
    <section class="home-hero">
      <div class="home-copy">
        <h1>探索心脏，<br />认识冠心病。</h1>
        <p class="lead">从三维心脏解剖到冠状动脉血流，直观理解心脏结构、生理功能与冠心病的发生机制。</p>
        <div class="home-actions">
          <RouterLink v-slot="{ href, navigate }" to="/explore" custom>
            <a :href="href" class="primary-link" @click="startExplore($event, navigate)">
              开始探索 <span aria-hidden="true">→</span>
            </a>
          </RouterLink>
          <RouterLink class="secondary-link" to="/atlas">医学百科</RouterLink>
        </div>
      </div>

      <section class="home-showcase" aria-labelledby="home-heart-heading">
        <h2 id="home-heart-heading" class="visually-hidden">写实心脏模型</h2>
        <div ref="stage" class="home-heart-stage">
          <HeartCanvas ref="showcase" :mode="homeShowcaseMode" :entity-id="null" hide-credit />
        </div>
        <p class="home-model-hint">
          <span class="home-hint-pointer">拖动旋转 · 滚轮缩放</span>
          <span class="home-hint-touch">拖动旋转 · 双指缩放</span>
        </p>
        <p class="home-model-disclaimer">医学教育用途，不作为临床诊断依据。</p>
      </section>
    </section>
  </section>
</template>

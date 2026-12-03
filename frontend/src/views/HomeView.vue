<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink } from 'vue-router'
import HeartCanvas from '../features/heart3d/HeartCanvas.vue'
import { startExploreFlight } from '../lib/exploreFlight'

const homeShowcaseMode = 'showcase' as const
const showcase = ref<InstanceType<typeof HeartCanvas> | null>(null)
const stage = ref<HTMLElement | null>(null)

function startExplore(event: MouseEvent, navigate: () => void) {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const narrow = window.matchMedia('(max-width: 760px)').matches
  if (!reduceMotion && !narrow) {
    const frame = showcase.value?.captureFrame()
    const stageElement = stage.value
    if (frame && stageElement) {
      const rect = stageElement.getBoundingClientRect()
      const visible = rect.bottom > 0 && rect.top < window.innerHeight
      if (visible) {
        const card = stageElement.closest('.home-showcase')
        const bottomRadius = card ? getComputedStyle(card).borderBottomLeftRadius : '0px'
        startExploreFlight({
          frame,
          rect: { x: rect.x, y: rect.y, width: rect.width, height: rect.height },
          radius: `0 0 ${bottomRadius} ${bottomRadius}`,
        })
      }
    }
  }
  navigate()
}
</script>

<template>
  <section class="home-view">
    <section class="home-hero">
      <div class="home-copy">
        <h1>看见结构，<br />理解流向。</h1>
        <p class="lead">从写实心脏外观开始观察，再进入可定位的解剖结构与完整血流路径。</p>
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
        <header class="home-showcase-heading">
          <div>
            <h2 id="home-heart-heading">真实人类心脏模型</h2>
          </div>
          <span>拖动旋转 · 滚轮缩放</span>
        </header>
        <div ref="stage" class="home-heart-stage">
          <HeartCanvas ref="showcase" :mode="homeShowcaseMode" :entity-id="null" hide-credit />
        </div>
      </section>
    </section>
  </section>
</template>

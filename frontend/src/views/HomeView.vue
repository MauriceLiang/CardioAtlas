<script setup lang="ts">
import { RouterLink } from 'vue-router'
import HeartCanvas from '../features/heart3d/HeartCanvas.vue'

const homeShowcaseMode = 'showcase' as const
</script>

<template>
  <section class="home-view">
    <section class="home-hero">
      <div class="home-copy">
        <h1>看见结构，<br />理解流向。</h1>
        <p class="lead">从写实心脏外观开始观察，再进入可定位的解剖结构与完整血流路径。</p>
        <div class="home-actions">
          <RouterLink class="primary-link" to="/explore">开始探索 <span aria-hidden="true">→</span></RouterLink>
          <RouterLink class="secondary-link" to="/atlas/topics">专题讲解</RouterLink>
        </div>
      </div>

      <section class="home-showcase" aria-labelledby="home-heart-heading">
        <header class="home-showcase-heading">
          <div>
            <h2 id="home-heart-heading">真实人类心脏模型</h2>
          </div>
          <span>拖动旋转 · 滚轮缩放</span>
        </header>
        <div class="home-heart-stage">
          <HeartCanvas :mode="homeShowcaseMode" :entity-id="null" hide-credit />
        </div>
      </section>
    </section>
  </section>
</template>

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
        <p class="lead">围绕结构定位、血流导览与可追溯来源，构建同一知识底座。</p>
        <div class="home-actions">
          <RouterLink class="primary-link" to="/explore">开始探索 <span aria-hidden="true">→</span></RouterLink>
          <RouterLink class="secondary-link" to="/present">专题讲解</RouterLink>
        </div>
      </div>

      <section class="home-heart-card" aria-labelledby="home-heart-heading">
        <h2 id="home-heart-heading" class="visually-hidden">写实心脏外观模型</h2>
        <HeartCanvas :mode="homeShowcaseMode" :entity-id="null" />
        <div class="home-model-caption">
          <span class="home-model-badge"><i aria-hidden="true"></i>外观导览 · 可交互模型</span>
          <span class="home-model-hint">拖动旋转 · 滚轮缩放</span>
        </div>
      </section>
    </section>
  </section>
</template>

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
          <RouterLink class="secondary-link" to="/present">专题讲解</RouterLink>
        </div>
      </div>

      <section class="home-showcase" aria-labelledby="home-heart-heading">
        <header class="home-showcase-heading">
          <div>
            <p class="eyebrow">首页模型 · 外观导览</p>
            <h2 id="home-heart-heading">Realistic Human Heart</h2>
          </div>
          <span>拖动旋转 · 滚轮缩放</span>
        </header>
        <div class="home-heart-stage">
          <HeartCanvas :mode="homeShowcaseMode" :entity-id="null" />
          <span class="home-model-badge"><i aria-hidden="true"></i>写实心脏外观</span>
        </div>
        <div class="home-model-facts" aria-label="模型用途与范围">
          <article>
            <h3>外部形态</h3>
            <p>旋转查看心脏整体轮廓与外部血管。</p>
          </article>
          <article>
            <h3>表面细节</h3>
            <p>保留原模型的颜色、法线与材质贴图。</p>
          </article>
          <article>
            <h3>内部结构</h3>
            <p>该模型不含切面或独立心腔、瓣膜网格。</p>
          </article>
        </div>
        <footer class="home-model-credit">
          <a href="https://sketchfab.com/3d-models/realistic-human-heart-3f8072336ce94d18b3d0d055a1ece089" target="_blank" rel="noreferrer">Realistic Human Heart · neshallads · Sketchfab</a>
          <span>授权 <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noreferrer">CC BY 4.0</a> · 文件未修改</span>
          <RouterLink :to="{ path: '/explore', query: { mode: 'reference' } }">进入解剖定位与结构讲解 →</RouterLink>
        </footer>
      </section>
    </section>
  </section>
</template>

<script setup lang="ts">
import { RouterLink, RouterView } from 'vue-router'
</script>

<template>
  <div class="app-shell">
    <header class="site-header">
      <RouterLink class="brand" to="/" aria-label="CardioAtlas 首页">
        <span class="brand-mark" aria-hidden="true"></span>
        <span>
          <strong>CardioAtlas</strong>
        </span>
      </RouterLink>

      <nav class="main-nav" aria-label="主导航">
        <RouterLink to="/explore" active-class="active">3D 探索</RouterLink>
        <RouterLink to="/mechanism" active-class="active">血流演示</RouterLink>
        <RouterLink to="/atlas" active-class="active">解剖百科</RouterLink>
        <RouterLink to="/graph" active-class="active">知识图谱</RouterLink>
        <RouterLink to="/assistant" active-class="active">AI 讲解</RouterLink>
        <RouterLink to="/present" active-class="active">医护讲解</RouterLink>
      </nav>

      <RouterLink class="nav-search" to="/atlas" aria-label="搜索解剖结构">
        <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="7" cy="7" r="4.5" /><path d="m10.5 10.5 3 3" /></svg>
        <span>结构搜索</span>
      </RouterLink>
    </header>

    <main class="main-content">
      <RouterView />
    </main>

    <footer class="site-footer">
      <span>内容用于医学知识学习，不提供个人诊断或治疗建议。</span>
      <span>CardioAtlas v1.3 · 开发基线</span>
    </footer>
  </div>
</template>

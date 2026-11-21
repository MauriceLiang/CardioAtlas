<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { getHealth } from './api/health'

const isCourseDemo = ref(false)
const route = useRoute()
const isFlowDemoRoute = () => route.path === '/explore' && ['heart_flow', 'coronary_flow', 'coronary_cfd', 'coronary_stenosis'].includes(String(route.query.demo || ''))
const isExploreRoute = () => route.path === '/explore' && !isFlowDemoRoute()
onMounted(async () => {
  try {
    const health = await getHealth()
    isCourseDemo.value = health.data.services.content === 'course_demo'
  } catch {
    // Pages retain their existing error handling when API health is unavailable.
  }
})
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
        <RouterLink to="/explore" active-class="route-active" :class="{ active: isExploreRoute() }">3D 探索</RouterLink>
        <RouterLink to="/explore?mode=reference&amp;demo=heart_flow" active-class="route-active" :class="{ active: isFlowDemoRoute() }">血流演示</RouterLink>
        <RouterLink to="/symptoms" active-class="active">症状学习</RouterLink>
        <RouterLink to="/atlas" active-class="active">解剖百科</RouterLink>
        <RouterLink to="/graph" active-class="active">知识图谱</RouterLink>
        <RouterLink to="/assistant" active-class="active">AI 讲解</RouterLink>
        <RouterLink to="/present" active-class="active">专题讲解</RouterLink>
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
      <span v-if="isCourseDemo" class="course-demo-notice" role="note">
        本内容依据公开机构资料整理，仅用于医学知识学习与讲解，不构成个人诊断、分诊或治疗建议，也不能替代专业医疗评估。
      </span>
      <span v-else>内容用于医学知识学习，不提供个人诊断或治疗建议。</span>
      <span class="footer-brand">{{ isCourseDemo ? 'CardioAtlas v1.3 · 课程演示' : 'CardioAtlas v1.3 · 开发基线' }}</span>
    </footer>
  </div>
</template>

<style scoped>
.course-demo-notice {
  flex: 1;
  min-width: 0;
  margin: 0;
  padding: 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ca-ink-2);
  background: transparent;
}
</style>

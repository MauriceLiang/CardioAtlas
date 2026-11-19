<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink, RouterView } from 'vue-router'
import { getHealth } from './api/health'

const isCourseDemo = ref(false)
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
        <RouterLink to="/explore" active-class="active">3D 探索</RouterLink>
        <RouterLink to="/mechanism" active-class="active">血流演示</RouterLink>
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

    <p v-if="isCourseDemo" class="course-demo-notice" role="note">
      课程教学演示内容依据公开机构资料整理，用于一般知识学习和软件交互展示；不用于个人诊断、分诊或治疗决策。
    </p>

    <main class="main-content">
      <RouterView />
    </main>

    <footer class="site-footer">
      <span>内容用于医学知识学习，不提供个人诊断或治疗建议。</span>
      <span>{{ isCourseDemo ? 'CardioAtlas v1.3 · 课程演示' : 'CardioAtlas v1.3 · 开发基线' }}</span>
    </footer>
  </div>
</template>

<style scoped>
.course-demo-notice {
  margin: 8px auto 0;
  padding: 9px 14px;
  width: min(100% - 32px, 1420px);
  font-size: 13px;
  line-height: 1.55;
  border: 1px solid currentColor;
  border-radius: 6px;
  color: #676767;
  background: transparent;
}
</style>

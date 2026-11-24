<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { getHealth } from './api/health'
import { workspaceNavigation } from './lib/workspaceRoutes.mjs'

const isCourseDemo = ref(false)
const route = useRoute()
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
        <RouterLink
          v-for="item in workspaceNavigation"
          :key="item.workspace"
          :to="item.to"
          class="workspace-nav-link"
          active-class=""
          exact-active-class=""
          :class="{ 'is-current': route.meta.workspace === item.workspace }"
          :aria-current="route.meta.workspace === item.workspace ? 'page' : undefined"
        >{{ item.label }}</RouterLink>
      </nav>

      <RouterLink class="nav-search" :to="{ path: '/atlas', query: { kind: 'anatomy', focusSearch: '1' } }" aria-label="搜索解剖结构">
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

<script setup lang="ts">
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { workspaceNavigation } from './lib/workspaceRoutes.mjs'

const route = useRoute()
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
  </div>
</template>

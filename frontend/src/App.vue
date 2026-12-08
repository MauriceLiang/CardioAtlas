<script setup lang="ts">
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { workspaceNavigation } from './lib/workspaceRoutes.mjs'
import ExploreFlightOverlay from './components/ExploreFlightOverlay.vue'

const route = useRoute()
</script>

<template>
  <div class="app-shell">
    <header class="site-header">
      <RouterLink class="brand" to="/" aria-label="冠心病专病知识智能服务平台 首页">
        <strong>冠心病专病知识智能服务平台</strong>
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

    </header>

    <main class="main-content">
      <RouterView />
    </main>

    <ExploreFlightOverlay />
  </div>
</template>

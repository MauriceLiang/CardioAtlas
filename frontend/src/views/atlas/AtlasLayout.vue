<script setup lang="ts">
import { RouterLink, RouterView, useRoute } from 'vue-router'

const route = useRoute()
const sections = [
  { name: 'atlas-catalog', label: '知识目录', to: '/atlas' },
  { name: 'atlas-symptoms', label: '症状学习', to: '/atlas/symptoms' },
  { name: 'atlas-topics', label: '专题讲解', to: '/atlas/topics' },
] as const
</script>

<template>
  <section class="atlas-workspace" aria-label="医学百科">
    <header class="atlas-workspace-header">
      <nav class="atlas-section-nav" aria-label="医学百科内容">
        <RouterLink
          v-for="section in sections"
          :key="section.name"
          :to="section.to"
          class="atlas-section-link"
          active-class=""
          exact-active-class=""
          :class="{ 'is-current': route.name === section.name }"
          :aria-current="route.name === section.name ? 'page' : undefined"
        >{{ section.label }}</RouterLink>
      </nav>
    </header>

    <div class="atlas-workspace-content">
      <RouterView />
    </div>
  </section>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { listSymptoms } from '../api/graph'
import type { Entity } from '../api/graph'

const items = ref<Entity[]>([])
const safetyNotice = ref('本页面只用于一般医学教育，不用于个人诊断；请勿输入个人症状或病历。')
const loading = ref(false)
const error = ref('')
const controller = new AbortController()

async function loadSymptoms() {
  loading.value = true
  error.value = ''
  try {
    const response = await listSymptoms(controller.signal)
    items.value = response.data.items
    safetyNotice.value = response.data.safetyNotice
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
      error.value = cause instanceof Error ? cause.message : '症状知识暂不可用'
    }
  } finally {
    loading.value = false
  }
}

onMounted(loadSymptoms)
onBeforeUnmount(() => controller.abort())
</script>

<template>
  <section class="education-page">
    <div class="page-heading">
      <div>
        <h1>症状与表现学习</h1>
        <p class="page-lead">查看经过审核的一般性知识关系。系统不收集个人健康描述，也不会从表现推断病因。</p>
      </div>
      <RouterLink class="secondary-link" to="/atlas">浏览知识目录</RouterLink>
    </div>

    <aside class="education-notice" role="note">
      <strong>安全说明</strong>
      <p>{{ safetyNotice }}</p>
    </aside>

    <p v-if="error" class="inline-error" role="alert">{{ error }}</p>
    <section class="education-panel" aria-label="已审核的症状教育主题">
      <h2 class="education-panel-title">已审核主题</h2>
      <div v-if="loading && !items.length" class="education-empty" role="status">正在读取审核后的教育主题…</div>
      <div v-else-if="!items.length" class="education-empty" data-testid="symptoms-empty">
        <strong>暂无已审核发布的症状主题</strong>
        <p>主题及其来源关系完成医护审核后会显示在这里。这里不会提供症状自测或个人风险判断。</p>
      </div>
      <ul v-else class="education-list">
        <li v-for="item in items" :key="item.id">
          <RouterLink :to="{ path: '/graph', query: { entityId: item.id } }">
            <strong>{{ item.zhName }}</strong>
            <span>{{ item.summary }}</span>
          </RouterLink>
        </li>
      </ul>
    </section>
  </section>
</template>

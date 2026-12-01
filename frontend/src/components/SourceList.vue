<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { getSource } from '../api/graph'
import type { Source } from '../api/graph'

const props = withDefaults(defineProps<{
  sourceIds?: string[]
  sources?: Source[]
  label?: string
  showInternalIds?: boolean
  safeExternalLinks?: boolean
}>(), {
  sourceIds: () => [],
  sources: () => [],
  label: '查看引用来源',
  showInternalIds: true,
  safeExternalLinks: false,
})

type SourceResult = { id: string; source: Source | null; error: string }
const remoteSources = ref<SourceResult[]>([])
const loading = ref(false)
const refreshKey = ref(0)
const embeddedSources = computed(() => new Map(props.sources.map((source) => [source.id, source])))
const normalizedIds = computed(() => [...new Set(props.sourceIds)].filter((id) => !embeddedSources.value.has(id)))
let activeController: AbortController | null = null
let generation = 0

watch([normalizedIds, refreshKey], async ([ids]) => {
  activeController?.abort()
  const controller = new AbortController()
  activeController = controller
  const currentGeneration = ++generation
  remoteSources.value = []
  if (!ids.length) {
    loading.value = false
    return
  }
  loading.value = true
  const results = await Promise.all(ids.map(async (id): Promise<SourceResult> => {
    try {
      return { id, source: (await getSource(id, controller.signal)).data, error: '' }
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === 'AbortError') return { id, source: null, error: '' }
      return { id, source: null, error: cause instanceof Error ? cause.message : '来源暂时无法读取' }
    }
  }))
  if (currentGeneration !== generation) return
  remoteSources.value = results
  loading.value = false
}, { immediate: true })

function retry() {
  refreshKey.value += 1
}

const resolvedSources = computed(() => [
  ...props.sources,
  ...remoteSources.value.flatMap((item) => item.source ? [item.source] : []),
])

function safeHref(value: string) {
  if (!props.safeExternalLinks) return value
  try {
    const url = new URL(value)
    return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : undefined
  } catch {
    return undefined
  }
}
</script>

<template>
  <details class="source-list">
    <summary>{{ label }} <span>({{ sourceIds.length + sources.length }})</span></summary>
    <p v-if="loading" class="source-list-state" role="status">正在读取来源信息…</p>
    <p v-else-if="!resolvedSources.length && !remoteSources.length" class="source-list-state">当前记录没有可展示的来源。</p>
    <ol v-if="resolvedSources.length" class="source-card-list">
      <li v-for="source in resolvedSources" :key="source.id" class="source-card">
        <a v-if="safeHref(source.url)" :href="safeHref(source.url)" target="_blank" rel="noopener noreferrer">{{ source.title }}</a>
        <span v-else>{{ source.title }}</span>
        <dl>
          <div v-if="showInternalIds"><dt>来源 ID</dt><dd>{{ source.id }}</dd></div>
          <div><dt>引用说明</dt><dd>{{ source.licenseNote }}</dd></div>
          <div v-if="source.checkedAt"><dt>核查日期</dt><dd>{{ source.checkedAt }}</dd></div>
          <div><dt>原始链接</dt><dd><a v-if="safeHref(source.url)" :href="safeHref(source.url)" target="_blank" rel="noopener noreferrer">{{ source.url }}</a><span v-else>未记录安全的网页链接</span></dd></div>
        </dl>
      </li>
    </ol>
    <template v-if="remoteSources.some((item) => item.error)">
      <ul class="source-list-errors" role="status">
        <li v-for="item in remoteSources.filter((entry) => entry.error)" :key="item.id">
          {{ showInternalIds ? `${item.id}：` : '' }}{{ item.error }}
        </li>
      </ul>
      <button class="source-retry" type="button" @click="retry">重新读取来源</button>
    </template>
  </details>
</template>

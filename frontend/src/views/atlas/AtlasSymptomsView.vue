<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import SourceList from '../../components/SourceList.vue'
import { getSymptomAssociations, getVisualManifest, listSymptoms } from '../../api/graph'
import type { Entity, SymptomAssociations } from '../../api/graph'
import { createMeshEntityIds } from '../../lib/visualTargets.mjs'

const route = useRoute()
const router = useRouter()
const items = ref<Entity[]>([])
const selected = ref<Entity | null>(null)
const associations = ref<SymptomAssociations | null>(null)
const meshEntityIds = ref(new Set<string>())
const safetyNotice = ref('本页面只用于一般医学教育，不用于个人诊断；请勿输入个人症状或病历。')
const loading = ref(false)
const associationLoading = ref(false)
const error = ref('')
const associationError = ref('')
const listController = new AbortController()
let associationController: AbortController | null = null
let associationGeneration = 0

const nodeLabels = computed(() => new Map((associations.value?.graph.nodes ?? []).map((node) => [node.id, node.label])))
const associationEdges = computed(() => associations.value?.graph.edges ?? [])
const relationshipLabels: Record<string, string> = { MAY_PRESENT_WITH: '可能伴随' }
const relationshipLabel = (type: string) => relationshipLabels[type] || '相关关系'

async function loadSymptoms() {
  loading.value = true
  error.value = ''
  const [symptomResult, manifestResult] = await Promise.allSettled([
    listSymptoms(listController.signal),
    getVisualManifest(listController.signal),
  ])
  if (symptomResult.status === 'fulfilled') {
    items.value = symptomResult.value.data.items
    safetyNotice.value = symptomResult.value.data.safetyNotice
    const queryId = typeof route.query.symptomId === 'string' ? route.query.symptomId : ''
    const requested = items.value.find((item) => item.id === queryId)
    if (requested) void loadAssociations(requested)
  } else if (!(symptomResult.reason instanceof DOMException && symptomResult.reason.name === 'AbortError')) {
    error.value = symptomResult.reason instanceof Error ? symptomResult.reason.message : '症状知识暂不可用'
  }
  if (manifestResult.status === 'fulfilled') {
    meshEntityIds.value = createMeshEntityIds(manifestResult.value.data.meshMappings)
  }
  loading.value = false
}

async function loadAssociations(item: Entity) {
  associationController?.abort()
  const controller = new AbortController()
  associationController = controller
  const generation = ++associationGeneration
  selected.value = item
  associations.value = null
  associationError.value = ''
  associationLoading.value = true
  try {
    associations.value = (await getSymptomAssociations(item.id, 2, controller.signal)).data
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') return
    if (generation === associationGeneration) {
      associationError.value = cause instanceof Error ? cause.message : '该主题的关联资料暂不可用'
    }
  } finally {
    if (generation === associationGeneration) associationLoading.value = false
  }
}

async function selectSymptom(item: Entity) {
  if (selected.value?.id === item.id && associations.value) {
    await loadAssociations(item)
    return
  }
  await router.push({ path: '/atlas/symptoms', query: { symptomId: item.id } })
  if (selected.value?.id !== item.id) await loadAssociations(item)
}

function openEntity(entityId: string, path: '/atlas' | '/graph' | '/explore') {
  const query = path === '/explore' ? { entityId } : { entityId }
  return router.push({ path, query })
}

watch(() => route.query.symptomId, (value) => {
  const item = items.value.find((candidate) => candidate.id === value)
  if (item && selected.value?.id !== item.id) void loadAssociations(item)
  if (!item && selected.value) {
    associationController?.abort()
    selected.value = null
    associations.value = null
    associationError.value = ''
  }
})

onMounted(loadSymptoms)
onBeforeUnmount(() => {
  listController.abort()
  associationController?.abort()
})
</script>

<template>
  <section class="education-page education-symptoms-page">
    <div class="page-heading">
      <div>
        <h2>症状与表现学习</h2>
        <p class="page-lead">浏览预设症状主题及其一般关联；不收集个人健康信息，也不据此推断病因。</p>
      </div>
    </div>

    <div class="symptom-layout" :class="{ 'has-selection': !!selected }">
      <section class="education-panel symptom-list-panel" aria-label="症状教学主题">
        <div class="education-panel-title-row">
          <h2 class="education-panel-title">教学主题</h2>
          <span v-if="items.length" class="topic-count">{{ items.length }} 个主题</span>
        </div>
        <aside class="education-notice" role="note">
          <strong>安全说明</strong>
          <p>{{ safetyNotice }}</p>
        </aside>
        <p v-if="error" class="inline-error" role="alert">
          {{ error }} <button class="text-action" type="button" @click="loadSymptoms">重试</button>
        </p>
        <div v-if="loading && !items.length" class="education-empty" role="status">正在读取症状教育主题…</div>
        <div v-else-if="!items.length" class="education-empty" data-testid="symptoms-empty">
          <strong>暂无当前模式可用的症状主题</strong>
          <p>请选择页面提供的教学示例，查看一般知识关联及其来源。这里不提供症状自测或个人风险判断。</p>
        </div>
        <ul v-else class="education-list symptom-list">
          <li v-for="item in items" :key="item.id">
            <button class="topic-choice" :class="{ 'topic-choice-active': selected?.id === item.id }" type="button" :aria-pressed="selected?.id === item.id" @click="selectSymptom(item)">
              <strong>{{ item.zhName }}</strong>
              <span>{{ item.summary || '查看通用知识关联' }}</span>
            </button>
          </li>
        </ul>
      </section>

      <section class="education-panel symptom-associations" aria-label="症状关联与来源" aria-live="polite">
        <template v-if="selected">
          <div class="section-heading">
            <div>
              <h2>{{ selected.zhName }}</h2>
              <p class="symptom-scope-meta">一般知识关联 · 非诊断</p>
            </div>
            <button class="text-action" type="button" @click="router.push({ path: '/atlas/symptoms' })">清除选择</button>
          </div>
          <p v-if="associationLoading" class="education-empty" role="status">正在读取关联与来源…</p>
          <p v-else-if="associationError" class="inline-error" role="alert">
            {{ associationError }} <button class="text-action" type="button" @click="loadAssociations(selected!)">重试</button>
          </p>
          <template v-else-if="associations">
            <p class="non-diagnostic-note">{{ associations.explanations.join(' ') }}</p>
            <div v-if="associationEdges.length" class="association-list">
              <article v-for="edge in associationEdges" :key="edge.id" class="association-item">
                <div class="association-direction">
                  <span>{{ nodeLabels.get(edge.fromId) || edge.fromId }}</span>
                  <span class="association-arrow">{{ relationshipLabel(edge.type) }} →</span>
                  <span>{{ nodeLabels.get(edge.toId) || edge.toId }}</span>
                </div>
                <div class="association-entity-links">
                  <button class="inline-link" type="button" @click="openEntity(edge.fromId, '/atlas')">查看 {{ nodeLabels.get(edge.fromId) || edge.fromId }}</button>
                  <button class="inline-link" type="button" @click="openEntity(edge.toId, '/atlas')">查看 {{ nodeLabels.get(edge.toId) || edge.toId }}</button>
                  <button class="inline-link" type="button" @click="openEntity(selected!.id, '/graph')">打开关系图谱</button>
                  <button
                    v-for="entityId in [edge.fromId, edge.toId].filter((id) => meshEntityIds.has(id))"
                    :key="entityId"
                    class="inline-link"
                    type="button"
                    @click="openEntity(entityId, '/explore')"
                  >在 3D 中定位 {{ nodeLabels.get(entityId) || entityId }}</button>
                </div>
                <details class="technical-reference">
                  <summary>查看关系编号</summary>
                  <code>{{ edge.statementId }}</code>
                </details>
                <SourceList :source-ids="edge.sourceIds" label="查看该关联的来源" />
              </article>
            </div>
            <p v-else class="education-empty">
              <strong>该主题暂时没有可查询的关联</strong>
              <span>仅展示当前模式允许且带有来源的关系。</span>
            </p>
            <SourceList :sources="associations.graph.sources" label="查看本主题的全部来源" />
          </template>
        </template>
        <div v-else class="detail-placeholder">
          <strong>选择一个教学主题</strong>
          <p>关联关系会在当前页展开；每条关系都提供原始来源和可继续查看的实体入口。</p>
        </div>
      </section>
    </div>
  </section>
</template>

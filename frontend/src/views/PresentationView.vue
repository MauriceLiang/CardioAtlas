<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import SourceList from '../components/SourceList.vue'
import { getHandout, getPresentationTopic, listPresentationTopics } from '../api/graph'
import type { Handout, PresentationTopic, PresentationTopicSummary } from '../api/graph'

const route = useRoute()
const router = useRouter()
const items = ref<PresentationTopicSummary[]>([])
const selectedId = ref('')
const audience = ref<'patient' | 'professional'>('patient')
const topic = ref<PresentationTopic | null>(null)
const handout = ref<Handout | null>(null)
const stepIndex = ref(0)
const loading = ref(false)
const detailLoading = ref(false)
const error = ref('')
let listController: AbortController | null = null
let topicController: AbortController | null = null
let listGeneration = 0
let topicGeneration = 0
const currentStep = computed(() => topic.value?.steps[stepIndex.value] || null)

async function loadTopics() {
  listController?.abort()
  const controller = new AbortController()
  listController = controller
  const generation = ++listGeneration
  loading.value = true
  error.value = ''
  try {
    const response = await listPresentationTopics(controller.signal)
    if (generation !== listGeneration) return
    items.value = response.data.items
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError') && generation === listGeneration) {
      error.value = cause instanceof Error ? cause.message : '讲解专题暂不可用'
    }
  } finally {
    if (generation === listGeneration) loading.value = false
  }
}

async function openTopic(id: string) {
  if (route.query.topicId === id) {
    void loadTopic(id, audience.value)
    return
  }
  await router.push({ path: '/present', query: { topicId: id, audience: audience.value } })
}

async function loadTopic(topicId = selectedId.value, requestedAudience = audience.value) {
  if (!topicId) return
  topicController?.abort()
  const controller = new AbortController()
  topicController = controller
  const generation = ++topicGeneration
  detailLoading.value = true
  error.value = ''
  topic.value = null
  handout.value = null
  stepIndex.value = 0
  try {
    const [topicResponse, handoutResponse] = await Promise.all([
      getPresentationTopic(topicId, requestedAudience, controller.signal),
      getHandout(topicId, requestedAudience, controller.signal),
    ])
    if (generation !== topicGeneration) return
    topic.value = topicResponse.data
    handout.value = handoutResponse.data
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError') && generation === topicGeneration) {
      error.value = cause instanceof Error ? cause.message : '讲解专题暂不可用'
    }
  } finally {
    if (generation === topicGeneration) detailLoading.value = false
  }
}

function changeAudience() {
  if (!selectedId.value) return
  void router.replace({ path: '/present', query: { topicId: selectedId.value, audience: audience.value } })
}

function retry() {
  if (selectedId.value) void loadTopic()
  else void loadTopics()
}

function printHandout() {
  if (handout.value) window.print()
}

onMounted(loadTopics)
watch(() => [route.query.topicId, route.query.audience], ([topicId, requestedAudience]) => {
  selectedId.value = typeof topicId === 'string' ? topicId : ''
  audience.value = requestedAudience === 'professional' ? 'professional' : 'patient'
  if (selectedId.value) void loadTopic(selectedId.value, audience.value)
  else {
    topicController?.abort()
    topicGeneration += 1
    detailLoading.value = false
    topic.value = null
    handout.value = null
  }
}, { immediate: true })
onBeforeUnmount(() => {
  listController?.abort()
  topicController?.abort()
})
</script>

<template>
  <section class="education-page">
    <div class="page-heading">
      <div>
        <h1>专题讲解与讲义</h1>
        <p class="page-lead">固定讲解专题使用可追溯来源，支持通用版和专业版切换；不读取个人健康资料。</p>
      </div>
      <RouterLink class="secondary-link" to="/symptoms">症状知识</RouterLink>
    </div>

    <section class="education-panel" aria-label="教学讲解专题">
      <div class="education-panel-title-row">
        <h2 class="education-panel-title">固定讲解专题</h2>
        <span class="education-method-badge">固定脚本 · 不调用大模型</span>
      </div>
      <p v-if="error" class="inline-error" role="alert">{{ error }} <button class="text-action" type="button" @click="retry">重试</button></p>
      <div v-if="loading && !items.length" class="education-empty" role="status">正在读取讲解专题…</div>
      <div v-else-if="!items.length" class="education-empty" data-testid="presentation-empty">
        <strong>暂无当前可用的讲解脚本</strong>
        <p>固定脚本支持通用版与专业版讲解，可离线查看来源并打印 A4 讲义。若列表为空，请检查 API 与课程演示数据。</p>
      </div>
      <ul v-else class="education-list">
        <li v-for="item in items" :key="item.id">
          <button class="topic-choice" type="button" :aria-pressed="selectedId === item.id" @click="openTopic(item.id)">
            <strong>{{ item.title }}</strong>
            <span v-if="item.purpose">{{ item.purpose }}</span>
            <small>版本 {{ item.revision }}</small>
          </button>
        </li>
      </ul>
    </section>

    <section v-if="selectedId" class="education-panel topic-detail-panel" aria-label="固定专题内容">
      <div class="section-heading">
        <div>
          <p class="eyebrow">{{ audience === 'patient' ? '通用版' : '专业版' }} · 事实 ID 保持一致</p>
          <h2>{{ topic?.title || '正在读取专题…' }}</h2>
        </div>
        <label class="audience-select">
          讲解版本
          <select v-model="audience" :disabled="detailLoading" @change="changeAudience">
            <option value="patient">通用版</option>
            <option value="professional">专业版</option>
          </select>
        </label>
      </div>
      <p v-if="detailLoading" role="status" class="topic-loading">正在读取讲解内容…</p>
      <div v-else-if="topic && currentStep" class="topic-step">
        <div class="topic-step-count">第 {{ stepIndex + 1 }} / {{ topic.steps.length }} 步</div>
        <p>{{ currentStep.text }}</p>
        <dl class="topic-evidence">
          <div><dt>事实 ID</dt><dd>{{ currentStep.factIds.join('、') }}</dd></div>
          <div><dt>来源 ID</dt><dd>{{ currentStep.sourceIds.join('、') }}</dd></div>
        </dl>
        <SourceList :source-ids="topic.sourceIds" label="查看专题引用来源" />
        <RouterLink
          v-if="currentStep.visualAction.sceneId"
          class="secondary-link"
          :to="{ path: '/explore', query: { mode: 'previous', demo: 'coronary_stenosis', sceneId: currentStep.visualAction.sceneId, step: currentStep.visualAction.parameters?.step } }"
        >在 3D 模型中查看原理步骤</RouterLink>
        <div class="topic-step-controls">
          <button class="secondary-button" type="button" :disabled="stepIndex === 0" @click="stepIndex -= 1">上一步</button>
          <button class="secondary-button" type="button" :disabled="stepIndex + 1 >= topic.steps.length" @click="stepIndex += 1">下一步</button>
        </div>
        <div v-if="topic.teachBackQuestions.length" class="teach-back">
          <strong>理解确认</strong>
          <ul><li v-for="question in topic.teachBackQuestions" :key="question">{{ question }}</li></ul>
        </div>
        <p class="topic-disclaimer">{{ topic.disclaimer }}</p>
      </div>
      <p v-else-if="error" class="inline-error" role="alert">{{ error }}</p>
      <div v-if="handout" class="topic-handout-actions">
        <span>讲义版本 {{ handout.revision }} · {{ handout.sources.length }} 个引用来源</span>
        <button class="primary-button" type="button" @click="printHandout">打印 A4 讲义</button>
      </div>
    </section>

    <article v-if="handout" class="print-handout" aria-hidden="true">
      <header>
        <h1>{{ handout.title }}</h1>
        <p>{{ handout.summary }}</p>
      </header>
      <section v-for="section in handout.sections" :key="section.heading">
        <h2>{{ section.heading }}</h2>
        <p>{{ section.body }}</p>
      </section>
      <footer>
        <h2>参考来源</h2>
        <ul><li v-for="source in handout.sources" :key="source.id">{{ source.title }} · {{ source.url }} · 核查日期 {{ source.checkedAt }}</li></ul>
        <p>{{ handout.disclaimer }}</p>
        <p>内容版本 {{ handout.revision }} · 一般知识教育，不用于个人诊断或治疗。</p>
      </footer>
    </article>

    <aside class="education-notice" role="note">
      <strong>隐私与用途</strong>
      <p>本页面不提供病情判断或个体化治疗建议；请勿录入姓名、病历或个人健康描述。</p>
    </aside>
  </section>
</template>

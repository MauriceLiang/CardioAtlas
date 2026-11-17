<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { getHandout, getPresentationTopic, listPresentationTopics } from '../api/graph'
import type { Handout, PresentationTopic, PresentationTopicSummary } from '../api/graph'

const items = ref<PresentationTopicSummary[]>([])
const selectedId = ref('')
const audience = ref<'patient' | 'professional'>('patient')
const topic = ref<PresentationTopic | null>(null)
const handout = ref<Handout | null>(null)
const stepIndex = ref(0)
const loading = ref(false)
const detailLoading = ref(false)
const error = ref('')
const controller = new AbortController()
const currentStep = computed(() => topic.value?.steps[stepIndex.value] || null)

async function loadTopics() {
  loading.value = true
  error.value = ''
  try {
    items.value = (await listPresentationTopics(controller.signal)).data.items
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
      error.value = cause instanceof Error ? cause.message : '讲解专题暂不可用'
    }
  } finally {
    loading.value = false
  }
}

async function openTopic(id: string) {
  selectedId.value = id
  await loadTopic()
}

async function loadTopic() {
  if (!selectedId.value) return
  detailLoading.value = true
  error.value = ''
  topic.value = null
  handout.value = null
  stepIndex.value = 0
  try {
    const [topicResponse, handoutResponse] = await Promise.all([
      getPresentationTopic(selectedId.value, audience.value, controller.signal),
      getHandout(selectedId.value, audience.value, controller.signal),
    ])
    topic.value = topicResponse.data
    handout.value = handoutResponse.data
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
      error.value = cause instanceof Error ? cause.message : '讲解专题暂不可用'
    }
  } finally {
    detailLoading.value = false
  }
}

function printHandout() {
  if (handout.value) window.print()
}

onMounted(loadTopics)
onBeforeUnmount(() => controller.abort())
</script>

<template>
  <section class="education-page">
    <div class="page-heading">
      <div>
        <h1>医护通用宣教工作台</h1>
        <p class="page-lead">审核后的固定讲解专题可用于通用知识教育；脚本使用来源可追溯的事实，不读取患者资料。</p>
      </div>
      <RouterLink class="secondary-link" to="/symptoms">症状知识</RouterLink>
    </div>

    <section class="education-panel" aria-label="已审核的固定讲解专题">
      <div class="education-panel-title-row">
        <h2 class="education-panel-title">固定讲解专题</h2>
        <span class="education-method-badge">固定脚本 · 不调用大模型</span>
      </div>
      <p v-if="error" class="inline-error" role="alert">{{ error }}</p>
      <div v-if="loading && !items.length" class="education-empty" role="status">正在读取已审核的固定专题…</div>
      <div v-else-if="!items.length" class="education-empty" data-testid="presentation-empty">
        <strong>暂无已审核的讲解脚本</strong>
        <p>医护审核完成后，专业版与通用版讲解会在此提供；脚本不依赖 LLM，未审核内容不会进入打印材料。</p>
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
          <select v-model="audience" :disabled="detailLoading" @change="loadTopic">
            <option value="patient">通用版</option>
            <option value="professional">专业版</option>
          </select>
        </label>
      </div>
      <p v-if="detailLoading" role="status" class="topic-loading">正在读取审核后的讲解内容…</p>
      <div v-else-if="topic && currentStep" class="topic-step">
        <div class="topic-step-count">第 {{ stepIndex + 1 }} / {{ topic.steps.length }} 步</div>
        <p>{{ currentStep.text }}</p>
        <dl class="topic-evidence">
          <div><dt>事实 ID</dt><dd>{{ currentStep.factIds.join('、') }}</dd></div>
          <div><dt>来源 ID</dt><dd>{{ currentStep.sourceIds.join('、') }}</dd></div>
        </dl>
        <RouterLink
          v-if="currentStep.visualAction.sceneId"
          class="secondary-link"
          :to="{ path: '/mechanism', query: { sceneId: currentStep.visualAction.sceneId, step: currentStep.visualAction.parameters?.step } }"
        >查看关联原理示意</RouterLink>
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
        <span>讲义版本 {{ handout.revision }} · {{ handout.sources.length }} 个审核来源</span>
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

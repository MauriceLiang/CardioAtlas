<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import SourceList from '../components/SourceList.vue'
import { explainQuestion, getVisualManifest, listEntities } from '../api/graph'
import type { ExplainResult } from '../api/graph'
import { createMeshEntityIds, createVisualActionLinks } from '../lib/visualTargets.mjs'

const question = ref('')
const result = ref<ExplainResult | null>(null)
const error = ref('')
const loading = ref(false)
const controller = new AbortController()
const approvedEntityIds = ref(new Set<string>())
const approvedEntityLabels = ref(new Map<string, string>())
const approvedMeshIds = ref(new Set<string>())
const approvedSceneIds = ref(new Set<string>())
const suggestedQuestions = [
  '冠状动脉与心肌供血有什么关系？',
  '冠状动脉狭窄原理示意有哪些限制？',
  '为什么胸部不适不能单独作为确诊依据？',
]

const modeLabel = computed(() => {
  if (!result.value) return '等待检索'
  if (result.value.status === 'blocked') return '安全拦截'
  if (result.value.status === 'insufficient_evidence') return '证据不足'
  if (result.value.answerMode === 'model') return '受控模型解释'
  if (result.value.answerMode === 'excerpt' && result.value.evidence.length) return '检索资料摘录'
  if (result.value.queryMode === 'hybrid') return '混合检索'
  if (result.value.queryMode === 'lexical_only') return 'FTS5 关键词检索'
  return '服务降级'
})

const validRelatedEntityIds = computed(() => (result.value?.relatedEntityIds ?? []).filter((id) => approvedEntityIds.value.has(id)))
const validVisualActions = computed(() => createVisualActionLinks(result.value?.visualActions ?? [], {
  entityIds: approvedEntityIds.value,
  meshEntityIds: approvedMeshIds.value,
  sceneIds: approvedSceneIds.value,
}).map((action) => {
  const entityId = action.to.query && 'entityId' in action.to.query ? action.to.query.entityId : undefined
  const entityName = typeof entityId === 'string' ? approvedEntityLabels.value.get(entityId) : undefined
  return entityName ? { ...action, label: `在 3D 中定位：${entityName}` } : action
}))

async function loadAllowedDestinations() {
  const [entities, visual] = await Promise.allSettled([
    listEntities({ page: 1, size: 100 }, controller.signal),
    getVisualManifest(controller.signal),
  ])
  if (entities.status === 'fulfilled') {
    approvedEntityIds.value = new Set(entities.value.data.items.map((entity) => entity.id))
    approvedEntityLabels.value = new Map(entities.value.data.items.map((entity) => [entity.id, entity.zhName]))
  }
  if (visual.status === 'fulfilled') {
    approvedMeshIds.value = createMeshEntityIds(visual.value.data.meshMappings)
    approvedSceneIds.value = new Set(visual.value.data.sceneIds)
  }
}

async function submitQuestion() {
  if (!question.value.trim() || loading.value) return
  loading.value = true
  error.value = ''
  result.value = null
  try {
    result.value = (await explainQuestion({ question: question.value.trim() }, controller.signal)).data
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
      error.value = cause instanceof Error ? cause.message : '知识服务暂不可用'
    }
  } finally {
    loading.value = false
  }
}

onMounted(loadAllowedDestinations)
onBeforeUnmount(() => controller.abort())
</script>

<template>
  <section class="assistant-page">
    <aside class="assistant-context-rail">
      <section class="assistant-context-card">
        <span class="context-label">当前模式</span>
          <strong>证据约束检索</strong>
          <p>页面按服务实际返回的检索与生成状态显示结果；无可引用证据时不会补写医学结论。</p>
        <RouterLink to="/explore">前往 3D 探索 <span aria-hidden="true">↗</span></RouterLink>
      </section>

      <aside class="assistant-privacy-card" role="note">
        <strong>请勿输入个人健康资料</strong>
        <p>不要填写姓名、病历、检查结果或个人健康描述。</p>
      </aside>
    </aside>

    <main class="assistant-chat">
      <header class="assistant-chat-heading">
        <div>
          <h1>与知识图谱对话</h1>
        </div>
        <RouterLink class="secondary-link" to="/graph">查看图谱</RouterLink>
      </header>

      <section class="assistant-panel" aria-label="一般医学知识问题">
        <form @submit.prevent="submitQuestion">
          <label for="assistant-question">输入一般知识问题</label>
          <textarea
            id="assistant-question"
            v-model="question"
            maxlength="500"
            rows="4"
            placeholder="追问：为什么瓣膜能防止血液倒流？"
            :disabled="loading"
          />
          <div class="assistant-controls">
            <span>{{ question.length }}/500 · 仅本次检索，不保存</span>
            <button type="submit" :disabled="loading || !question.trim()">
              {{ loading ? '正在检索…' : '检索教学资料' }} <span aria-hidden="true">→</span>
            </button>
          </div>
        </form>
      </section>

      <section class="assistant-suggestion-section" aria-labelledby="assistant-suggestions-title">
        <header class="assistant-suggestion-heading">
          <h2 id="assistant-suggestions-title">示例问题</h2>
          <p>点击后填入输入框，提交前可继续编辑</p>
        </header>
        <div class="assistant-suggestions">
          <button v-for="suggestion in suggestedQuestions" :key="suggestion" type="button" @click="question = suggestion">
            {{ suggestion }}
          </button>
        </div>
      </section>

      <section v-if="error" class="assistant-result assistant-error" role="alert">
        <strong>暂时无法完成检索</strong>
        <p>{{ error }}</p>
        <button class="text-action" type="button" :disabled="loading" @click="submitQuestion">重试</button>
      </section>

      <section v-if="result" class="assistant-result" aria-live="polite" data-testid="assistant-result">
        <div class="result-heading">
          <div>
            <h2>{{ result.status === 'blocked' ? '请先查看安全说明' : result.status === 'insufficient_evidence' ? '暂无足够的引用资料' : '本次检索结果' }}</h2>
          </div>
          <span class="status-pill">{{ result.status }} · {{ modeLabel }}</span>
        </div>
        <p>{{ result.answer }}</p>
        <p class="privacy-note">{{ result.safetyNotice }}</p>
        <div v-if="validRelatedEntityIds.length" class="assistant-related-links">
          <strong>相关知识实体</strong>
          <RouterLink
            v-for="entityId in validRelatedEntityIds"
            :key="entityId"
            :to="{ path: '/atlas', query: { entityId } }"
            :title="entityId"
          >{{ approvedEntityLabels.get(entityId) ?? entityId }}</RouterLink>
        </div>
        <div v-if="validVisualActions.length" class="assistant-visual-actions">
          <RouterLink v-for="(action, index) in validVisualActions" :key="`${action.label}-${index}`" class="secondary-link" :to="action.to">{{ action.label }}</RouterLink>
        </div>
      </section>

      <aside class="assistant-boundary" role="note">
        <strong>不提供个人诊断、分诊或治疗建议</strong>
        <p>如果你或他人正出现疑似急症，请立即联系所在地急救服务并尽快获得现场专业帮助。不要在这里继续提问等待判断。</p>
      </aside>
    </main>

    <aside class="assistant-evidence-rail" aria-label="检索证据">
      <header><h2>证据与引用</h2></header>
      <template v-if="result">
        <ol v-if="result.evidence.length" class="assistant-evidence-list">
          <li v-for="item in result.evidence" :key="item.chunkId">
            <span class="evidence-index">{{ item.chunkId }}</span>
            <strong>{{ item.title || item.chunkId }}</strong>
            <p>{{ item.passage }}</p>
            <small>Statement：{{ item.statementIds.join('、') }}<br />Source：{{ item.sourceId }}</small>
          </li>
        </ol>
        <ul v-if="result.citations.length" class="citation-list">
          <li v-for="citation in result.citations" :key="citation.chunkId">
            <a v-if="citation.url" :href="citation.url" target="_blank" rel="noreferrer">{{ citation.sourceId }} · {{ citation.chunkId }}</a>
            <span v-else>{{ citation.sourceId }} · {{ citation.chunkId }}</span>
          </li>
        </ul>
        <SourceList v-if="result.citations.length" :source-ids="[...new Set(result.citations.map((citation) => citation.sourceId))]" label="查看本次引用来源" />
        <p v-if="!result.evidence.length && !result.citations.length" class="evidence-empty">本次检索没有返回可引用的教学资料。</p>
      </template>
      <div v-else class="evidence-empty">
        <strong>等待检索</strong>
        <p>提交问题后，这里会显示服务返回的资料片段与来源。</p>
      </div>
      <p class="evidence-note">仅展示服务实际返回的引用；不会补造示例证据。</p>
    </aside>
  </section>
</template>

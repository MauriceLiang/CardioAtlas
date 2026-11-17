<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { explainQuestion } from '../api/graph'
import type { ExplainResult } from '../api/graph'

const question = ref('')
const result = ref<ExplainResult | null>(null)
const error = ref('')
const loading = ref(false)
const controller = new AbortController()
const suggestedQuestions = [
  '血液从左心室出来后先经过哪里？',
  '三尖瓣的作用是什么？',
  '主动脉和左心室是什么关系？',
  '为什么瓣膜能防止血液倒流？',
  '肺循环和体循环有什么区别？',
  '模型里为什么没有瓣膜网格？',
]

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

onBeforeUnmount(() => controller.abort())
</script>

<template>
  <section class="assistant-page">
    <aside class="assistant-context-rail">
      <section class="assistant-context-card">
        <span class="context-label">当前模式</span>
        <strong>通用知识检索</strong>
        <p>回答仅依据已审核、可追溯的资料；当前不调用大语言模型。</p>
        <RouterLink to="/explore">前往 3D 探索 <span aria-hidden="true">↗</span></RouterLink>
      </section>

      <p class="assistant-rail-title">试试这样问</p>
      <div class="assistant-suggestions">
        <button v-for="suggestion in suggestedQuestions" :key="suggestion" type="button" @click="question = suggestion">
          <span aria-hidden="true">↳</span>{{ suggestion }}
        </button>
      </div>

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
              {{ loading ? '正在检索…' : '检索已审核资料' }} <span aria-hidden="true">→</span>
            </button>
          </div>
        </form>
      </section>

      <section v-if="error" class="assistant-result assistant-error" role="alert">
        <strong>暂时无法完成检索</strong>
        <p>{{ error }}</p>
      </section>

      <section v-if="result" class="assistant-result" aria-live="polite" data-testid="assistant-result">
        <div class="result-heading">
          <div>
            <p class="eyebrow">{{ result.status === 'blocked' ? '安全提示' : result.status === 'insufficient_evidence' ? '证据不足' : '检索状态' }}</p>
            <h2>{{ result.status === 'blocked' ? '请先查看安全说明' : result.status === 'insufficient_evidence' ? '暂无足够的已审核资料' : '本次检索结果' }}</h2>
          </div>
          <span class="status-pill">{{ result.status }} · {{ result.queryMode === 'lexical_only' ? 'FTS5 关键词检索' : result.queryMode }}</span>
        </div>
        <p>{{ result.answer }}</p>
        <p class="privacy-note">{{ result.safetyNotice }}</p>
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
        <p v-if="!result.evidence.length && !result.citations.length" class="evidence-empty">本次检索没有返回可引用的已审核资料。</p>
      </template>
      <div v-else class="evidence-empty">
        <span aria-hidden="true">↗</span>
        <p>提交问题后，这里显示本次实际返回的资料片段与来源。</p>
      </div>
      <p class="evidence-note">仅展示服务实际返回的引用；不会补造示例证据。</p>
    </aside>
  </section>
</template>

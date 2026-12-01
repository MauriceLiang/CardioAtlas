<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { ArrowDown, ArrowUp, BookOpen, Check, ChevronRight, Copy, HeartPulse, Network, PanelLeft, Plus, Square, UserRound, X } from '@lucide/vue'
import { RouterLink } from 'vue-router'
import SourceList from '../components/SourceList.vue'
import {
  cancelChatTurn,
  createChatSession,
  deleteChatSession,
  getChatClientId,
  getChatSession,
  listChatSessions,
  streamChatMessage,
} from '../api/chat'
import type { ChatMessage, ChatSession } from '../api/chat'
import { getVisualManifest, listEntities } from '../api/graph'
import type { ExplainResult } from '../api/graph'
import { createMeshEntityIds, createVisualActionLinks } from '../lib/visualTargets.mjs'

const sessions = ref<ChatSession[]>([])
const activeSession = ref<ChatSession | null>(null)
const question = ref('')
const loading = ref(false)
const stopping = ref(false)
const loadingStage = ref('')
const currentRequestId = ref('')
const error = ref('')
const showEvidence = ref(false)
const selectedEvidenceMessageId = ref('')
const detailView = ref<'sources' | 'graph'>('sources')
const selectedCitation = ref(0)
const detailPanel = ref<HTMLElement | null>(null)
const detailClose = ref<HTMLButtonElement | null>(null)
const mobileMenu = ref<HTMLButtonElement | null>(null)
const sidebarClose = ref<HTMLButtonElement | null>(null)
const compact = ref(false)
const overlayDetails = ref(false)
let detailTrigger: HTMLElement | null = null
let overviewReturnSelector = ''
const sidebarOpen = ref(false)
const initializing = ref(true)
const approvedEntityIds = ref(new Set<string>())
const approvedEntityLabels = ref(new Map<string, string>())
const approvedMeshIds = ref(new Set<string>())
const approvedSceneIds = ref(new Set<string>())
const textarea = ref<HTMLTextAreaElement | null>(null)
const messageScroller = ref<HTMLElement | null>(null)
const controller = ref<AbortController | null>(null)
let streamEpoch = 0
let userWasNearBottom = true
const copiedMessageId = ref('')
let copyResetTimer: number | undefined
let composerObserver: ResizeObserver | undefined
let composerWidth = 0
const maxQuestionLength = 4000
const generalBoundary = '仅供一般知识学习，不用于个人诊断、分诊或治疗决策。'
const modelBoundary = '受控模型只整理本次检索证据；不提供个人诊断、分诊或治疗建议。'

const suggestedQuestions = [
  '心脏有哪四个腔？',
  '冠状动脉如何为心肌供血？',
  '心脏瓣膜怎样帮助血液单向流动？',
  '心电图和心脏超声有什么不同？',
]

const messages = computed(() => activeSession.value?.messages ?? [])
const latestAssistant = computed(() => [...messages.value].reverse().find((message) => message.role === 'assistant'))
const panelMessage = computed(() => {
  if (showEvidence.value) return messages.value.find((message) => message.id === selectedEvidenceMessageId.value)
  const latest = latestAssistant.value
  return latest?.status === 'completed' && latest.snapshot ? latest : undefined
})
const selectedSnapshot = computed(() => panelMessage.value?.snapshot)
const selectedReferences = computed(() => answerReferences(selectedSnapshot.value))
const supportingEvidence = computed(() => selectedSnapshot.value?.evidence.filter((item) =>
  !selectedReferences.value.some(({ evidence }) => evidence === item),
) ?? [])
const selectedGraphEntities = computed(() => panelMessage.value ? relatedEntities(panelMessage.value) : [])
const selectedGraphEdges = computed(() => panelMessage.value ? relatedGraphEdges(panelMessage.value) : [])
const selectedVisualLinks = computed(() => panelMessage.value ? visualLinks(panelMessage.value) : [])
const hasGraphDetails = computed(() => Boolean(
  selectedGraphEntities.value.length || selectedGraphEdges.value.length || selectedVisualLinks.value.length,
))
const overviewSources = computed(() => selectedReferences.value.length
  ? selectedReferences.value.slice(0, 2)
  : supportingEvidence.value.slice(0, 2).map((evidence) => ({ evidence, number: 0 })),
)
const overviewGraphEdges = computed(() => {
  const entityIds = new Set(selectedGraphEntities.value.map(({ id }) => id))
  const score = (edge: typeof selectedGraphEdges.value[number]) =>
    Number(entityIds.has(edge.fromId)) + Number(entityIds.has(edge.toId))
  return [...selectedGraphEdges.value].sort((a, b) => score(b) - score(a)).slice(0, 4)
})
const overviewStatus = computed(() => {
  if (initializing.value) return '正在读取当前对话…'
  if (loading.value && latestAssistant.value?.status === 'pending') return '回答完成后，这里会显示可核对的来源和关联图谱。'
  if (!messages.value.length) return '发送知识问题后，可在这里查看回答依据和相关图谱。'
  return '本轮暂无可展示的来源或图谱关系。'
})
const selectedSources = computed(() => {
  const unique = new Map<string, { id: string; title: string; url: string; licenseNote: string; checkedAt?: string }>()
  for (const { evidence: item } of selectedReferences.value) {
    if (!item.sourceTitle) continue
    unique.set(item.sourceId, {
      id: item.sourceId,
      title: item.sourceTitle,
      url: item.url,
      licenseNote: item.sourceLicenseNote ?? '来源许可信息未记录',
      checkedAt: item.sourceCheckedAt,
    })
  }
  return [...unique.values()]
})
const maxLengthWarning = 0.9 * maxQuestionLength

function answerReferences(snapshot?: ExplainResult) {
  if (!snapshot) return []
  const citedChunks = new Set<string>()
  return snapshot.citations.flatMap((citation) => {
    const evidence = snapshot.evidence.find((item) =>
      item.chunkId === citation.chunkId && item.sourceId === citation.sourceId &&
      citation.statementIds.length > 0 && citation.statementIds.every((id) => item.statementIds.includes(id)),
    )
    if (!evidence || citedChunks.has(evidence.chunkId)) return []
    citedChunks.add(evidence.chunkId)
    return [{ evidence, number: citedChunks.size }]
  })
}

function newMessageId(): string {
  return crypto.randomUUID()
}

async function copyAnswer(message: ChatMessage) {
  try {
    await navigator.clipboard.writeText(message.content)
    copiedMessageId.value = message.id
    if (copyResetTimer) window.clearTimeout(copyResetTimer)
    copyResetTimer = window.setTimeout(() => { copiedMessageId.value = '' }, 1800)
  } catch {
    error.value = '无法复制回答，请检查浏览器剪贴板权限。'
  }
}

function sourceHost(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return '来源链接'
  }
}

function makeLocalMessage(role: ChatMessage['role'], content: string, status: ChatMessage['status'], id = newMessageId()): ChatMessage {
  return { id, role, content, status, createdAt: new Date().toISOString(), revision: 1 }
}

function rememberSession(session: ChatSession) {
  const current = sessions.value.filter((item) => item.id !== session.id)
  sessions.value = [session, ...current].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
}

async function reloadSessionList() {
  sessions.value = await listChatSessions()
  sessions.value.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
}

async function loadAllowedDestinations() {
  const signal = controller.value?.signal
  const [entities, visual] = await Promise.allSettled([
    listEntities({ page: 1, size: 100 }, signal),
    getVisualManifest(signal),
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

async function initialize() {
  getChatClientId()
  try {
    await Promise.all([reloadSessionList(), loadAllowedDestinations()])
    if (sessions.value.length) {
      activeSession.value = await getChatSession(sessions.value[0].id)
      rememberSession(activeSession.value)
    } else {
      activeSession.value = await createChatSession()
      rememberSession(activeSession.value)
    }
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '无法连接对话服务'
  } finally {
    initializing.value = false
  }
}

async function createConversation() {
  if (loading.value) stopGeneration()
  error.value = ''
  showEvidence.value = false
  selectedEvidenceMessageId.value = ''
  sidebarOpen.value = false
  try {
    const session = await createChatSession()
    activeSession.value = session
    rememberSession(session)
    await nextTick()
    textarea.value?.focus()
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '无法新建对话'
  }
}

async function openConversation(id: string) {
  if (activeSession.value?.id === id) {
    closeSidebar()
    return
  }
  if (loading.value) stopGeneration()
  error.value = ''
  const epoch = streamEpoch
  try {
    const session = await getChatSession(id)
    if (epoch !== streamEpoch) return
    activeSession.value = session
    rememberSession(session)
    selectedEvidenceMessageId.value = ''
    showEvidence.value = false
    sidebarOpen.value = false
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '无法打开该对话'
  }
}

async function removeConversation(session: ChatSession) {
  if (!window.confirm(`删除“${session.title || '新对话'}”？此操作会清除此会话的内存记录。`)) return
  try {
    await deleteChatSession(session.id)
    sessions.value = sessions.value.filter((item) => item.id !== session.id)
    if (activeSession.value?.id === session.id) {
      showEvidence.value = false
      selectedEvidenceMessageId.value = ''
      activeSession.value = sessions.value.length
        ? await getChatSession(sessions.value[0].id)
        : await createChatSession()
      rememberSession(activeSession.value)
    }
    if (!sessions.value.some((item) => item.id === session.id)) error.value = ''
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '无法删除对话'
  }
}

function retryFor(message: ChatMessage) {
  const index = messages.value.findIndex((item) => item.id === message.id)
  const previousUser = [...messages.value.slice(0, index)].reverse().find((item) => item.role === 'user')
  if (previousUser) void submitQuestion({ user: previousUser, assistant: message })
}

function onScroll() {
  const element = messageScroller.value
  if (!element) return
  userWasNearBottom = element.scrollHeight - element.scrollTop - element.clientHeight < 120
}

async function scrollToBottom(force = false) {
  await nextTick()
  const element = messageScroller.value
  if (element && (force || userWasNearBottom)) element.scrollTop = element.scrollHeight
}

function setSnapshot(message: ChatMessage, snapshot: ExplainResult) {
  message.snapshot = snapshot
  if (snapshot.answer && !message.content) message.content = snapshot.answer
}

function applyDoneMessage(target: ChatMessage, completed?: ChatMessage) {
  if (!completed) {
    target.status = 'completed'
    return
  }
  target.id = completed.id || target.id
  target.content = completed.content ?? target.content
  target.status = completed.status ?? 'completed'
  target.intent = completed.intent
  target.createdAt = completed.createdAt || target.createdAt
  target.revision = completed.revision || target.revision
  if (completed.snapshot) target.snapshot = completed.snapshot
}

async function submitQuestion(retry?: { user: ChatMessage; assistant: ChatMessage }) {
  const content = retry?.user.content ?? question.value.trim()
  if (!content || loading.value || initializing.value) return
  if (!activeSession.value) {
    try {
      activeSession.value = await createChatSession()
      rememberSession(activeSession.value)
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : '无法新建对话'
      return
    }
  }

  error.value = ''
  const session = activeSession.value
  const clientMessageId = retry?.user.id ?? newMessageId()
  if (!retry) {
    const userMessage = makeLocalMessage('user', content, 'pending', clientMessageId)
    session.messages.push(userMessage)
    question.value = ''
    if (!session.title || session.title === '新对话' || session.title === '新会话') session.title = content.slice(0, 32)
  } else {
    retry.user.status = 'pending'
  }
  const assistantMessage = retry?.assistant ?? reactive(makeLocalMessage('assistant', '', 'pending'))
  assistantMessage.status = 'pending'
  assistantMessage.content = ''
  assistantMessage.snapshot = undefined
  if (!retry) session.messages.push(assistantMessage)
  rememberSession(session)

  loading.value = true
  loadingStage.value = '正在检查问题'
  controller.value = new AbortController()
  const thisEpoch = ++streamEpoch
  await scrollToBottom(true)
  try {
    await streamChatMessage(
      session.id,
      { clientMessageId, content, expectedVersion: session.version, webMode: false },
      {
        onAccepted: (event) => {
          if (thisEpoch !== streamEpoch) return
          if (event.version !== undefined) session.version = event.version
          if (event.messageId) assistantMessage.id = event.messageId
          if (event.requestId) currentRequestId.value = event.requestId
        },
        onStage: (stage) => {
          if (thisEpoch === streamEpoch) loadingStage.value = stageLabel(stage)
        },
        onDelta: (text) => {
          if (thisEpoch !== streamEpoch) return
          assistantMessage.content += text
          void scrollToBottom()
        },
        onEvidence: (snapshot) => {
          if (thisEpoch !== streamEpoch) return
          setSnapshot(assistantMessage, snapshot)
        },
        onDone: (message) => {
          if (thisEpoch !== streamEpoch) return
          applyDoneMessage(assistantMessage, message)
          const userMessage = session.messages.find((item) => item.id === clientMessageId)
          if (userMessage) userMessage.status = 'completed'
          currentRequestId.value = ''
        },
      },
      controller.value.signal,
    )
    if (thisEpoch === streamEpoch) {
      const latest = await getChatSession(session.id).catch(() => null)
      if (latest && thisEpoch === streamEpoch && activeSession.value?.id === session.id) {
        activeSession.value = latest
        rememberSession(latest)
      }
    }
  } catch (cause) {
    if (thisEpoch === streamEpoch && !(cause instanceof DOMException && cause.name === 'AbortError')) {
      error.value = cause instanceof TypeError
        ? '无法连接问答服务。请检查网络后重试这一轮。'
        : cause instanceof Error ? cause.message : '回答生成失败，请重试。'
      assistantMessage.status = 'failed'
      if (!assistantMessage.content) assistantMessage.content = '这条消息暂未收到回答。可以重试。'
      const user = session.messages.find((message) => message.id === clientMessageId)
      if (user) user.status = 'failed'
      const latest = await getChatSession(session.id).catch(() => null)
      if (latest && thisEpoch === streamEpoch && activeSession.value?.id === session.id &&
        latest.messages.some((item) => item.role === 'assistant' && item.id === assistantMessage.id && item.status !== 'pending')) {
        activeSession.value = latest
        rememberSession(latest)
      }
    } else if (assistantMessage.status === 'pending') {
      assistantMessage.status = 'cancelled'
      assistantMessage.content = assistantMessage.content || '已停止生成。'
    }
  } finally {
    if (thisEpoch === streamEpoch) {
      loading.value = false
      loadingStage.value = ''
      currentRequestId.value = ''
      stopping.value = false
      controller.value = null
      await scrollToBottom()
    }
  }
}

async function stopGeneration() {
  if (stopping.value) return
  const activeController = controller.value
  const sessionId = activeSession.value?.id
  const requestId = currentRequestId.value
  if (!activeController) return

  if (sessionId && requestId) {
    stopping.value = true
    loadingStage.value = '正在请求取消'
    try {
      await cancelChatTurn(sessionId, requestId)
    } catch {
      // Still stop the local stream if the cancellation endpoint is unavailable.
    }
  }

  if (controller.value !== activeController) return
  activeController.abort()
  controller.value = null
  currentRequestId.value = ''
  stopping.value = false
  loading.value = false
  loadingStage.value = ''
}

function stageLabel(stage: string) {
  const labels: Record<string, string> = {
    queued: '已加入处理队列',
    safety_check: '正在检查安全边界',
    rewriting: '正在整理追问上下文',
    retrieving: '正在检索教学资料',
    reranking: '正在筛选相关证据',
    generating: '正在整理回答',
    validating: '正在核对引用',
  }
  return labels[stage] ?? stage
}

async function openDetails(message: ChatMessage, view: 'sources' | 'graph', event: MouseEvent, number = 0) {
  detailTrigger = event.currentTarget instanceof HTMLElement ? event.currentTarget : null
  const overviewAction = detailTrigger?.dataset.overviewAction
  overviewReturnSelector = overviewAction ? `[data-overview-action="${overviewAction}"]` : ''
  selectedEvidenceMessageId.value = message.id
  detailView.value = view
  selectedCitation.value = number
  showEvidence.value = true
  await nextTick()
  if (!showEvidence.value) return
  const item = number ? detailPanel.value?.querySelector<HTMLElement>(`#chat-reference-${number}`) : null
  if (item) {
    item.focus({ preventScroll: true })
    item.scrollIntoView({ block: 'nearest' })
  } else {
    if (detailPanel.value) detailPanel.value.scrollTop = 0
    detailClose.value?.focus()
  }
}

async function closeDetails() {
  showEvidence.value = false
  await nextTick()
  if (detailPanel.value) detailPanel.value.scrollTop = 0
  const target = detailTrigger?.isConnected
    ? detailTrigger
    : overviewReturnSelector ? detailPanel.value?.querySelector<HTMLElement>(overviewReturnSelector) : null
  target?.focus({ preventScroll: true })
  detailTrigger = null
  overviewReturnSelector = ''
}

async function openSidebar() {
  if (showEvidence.value) await closeDetails()
  sidebarOpen.value = true
  await nextTick()
  sidebarClose.value?.focus()
}

async function closeSidebar() {
  sidebarOpen.value = false
  await nextTick()
  mobileMenu.value?.focus({ preventScroll: true })
}

function closeOverlay(event: KeyboardEvent) {
  if (event.defaultPrevented || event.isComposing) return
  if (sidebarOpen.value) void closeSidebar()
  else if (showEvidence.value) void closeDetails()
}

function evidenceMode(snapshot?: ExplainResult) {
  if (!snapshot) return '普通对话'
  if (snapshot.status === 'blocked') return '安全提示'
  if (snapshot.status === 'insufficient_evidence') return '证据不足'
  if (snapshot.answerMode === 'model') return '受控模型整理'
  if (snapshot.answerMode === 'excerpt') return '资料摘录'
  return '未生成医学结论'
}

function relatedEntities(message: ChatMessage) {
  const ids = message.snapshot?.relatedEntityIds ?? []
  return ids.filter((id) => approvedEntityIds.value.has(id)).map((id) => ({ id, label: approvedEntityLabels.value.get(id) ?? id }))
}

function relatedGraphEdges(message: ChatMessage) {
  const graph = message.snapshot?.subgraph
  if (!graph) return []
  const nodes = new Map(graph.nodes.map((node) => [node.id, node]))
  return graph.edges
    .filter((edge) => approvedEntityIds.value.has(edge.fromId) && approvedEntityIds.value.has(edge.toId))
    .filter((edge) => nodes.has(edge.fromId) && nodes.has(edge.toId) && edge.sourceIds.length > 0 && Boolean(edge.statementId))
    .map((edge) => ({
      ...edge,
      fromLabel: approvedEntityLabels.value.get(edge.fromId) ?? nodes.get(edge.fromId)?.label ?? edge.fromId,
      toLabel: approvedEntityLabels.value.get(edge.toId) ?? nodes.get(edge.toId)?.label ?? edge.toId,
    }))
}

function relationLabel(type: string) {
  const labels: Record<string, string> = {
    PART_OF: '属于',
    SUPPLIES: '供血给',
    MAY_CONTRIBUTE_TO: '可能参与',
    MAY_PRESENT_WITH: '可能伴随',
    ILLUSTRATED_BY: '由示意图说明',
    ABOUT: '相关主题',
  }
  return labels[type] ?? type
}

function visualLinks(message: ChatMessage) {
  return createVisualActionLinks(message.snapshot?.visualActions ?? [], {
    entityIds: approvedEntityIds.value,
    meshEntityIds: approvedMeshIds.value,
    sceneIds: approvedSceneIds.value,
  }).map((action) => {
    const id = action.to.query && 'entityId' in action.to.query ? action.to.query.entityId : undefined
    const entityName = typeof id === 'string' ? approvedEntityLabels.value.get(id) : undefined
    return entityName ? { ...action, label: `在 3D 中定位：${entityName}` } : action
  })
}

function handleComposerKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229 &&
    !window.matchMedia('(pointer: coarse)').matches) {
    event.preventDefault()
    void submitQuestion()
  }
}

function handleSubmit() {
  void submitQuestion()
}

function useSuggestion(text: string) {
  question.value = text
  textarea.value?.focus()
}

function resizeComposer() {
  const input = textarea.value
  if (!input) return
  const scrollTop = input.scrollTop
  input.style.height = 'auto'
  input.style.height = `${input.scrollHeight}px`
  input.scrollTop = scrollTop
}

const compactQuery = '(max-width: 760px)'
const overlayQuery = '(max-width: 1120px)'

function updateLayout() {
  compact.value = window.matchMedia(compactQuery).matches
  overlayDetails.value = window.matchMedia(overlayQuery).matches
  if (!compact.value) sidebarOpen.value = false
}

watch(question, resizeComposer, { flush: 'post' })
watch(() => activeSession.value?.id, () => {
  userWasNearBottom = true
  void scrollToBottom(true)
}, { flush: 'post' })
onMounted(() => {
  void initialize()
  updateLayout()
  window.addEventListener('resize', updateLayout)
  resizeComposer()
  if (!textarea.value || typeof ResizeObserver === 'undefined') return
  composerObserver = new ResizeObserver(([entry]) => {
    if (entry.contentRect.width === composerWidth) return
    composerWidth = entry.contentRect.width
    resizeComposer()
  })
  composerObserver.observe(textarea.value)
})
onBeforeUnmount(() => {
  composerObserver?.disconnect()
  window.removeEventListener('resize', updateLayout)
  if (copyResetTimer) window.clearTimeout(copyResetTimer)
  streamEpoch += 1
  controller.value?.abort()
})
</script>

<template>
  <section class="chat-workspace" @keydown.esc="closeOverlay">
    <aside
      id="chat-conversations"
      class="chat-sidebar"
      :class="{ 'sidebar-open': sidebarOpen }"
      :inert="(compact && !sidebarOpen) || (overlayDetails && showEvidence)"
      aria-labelledby="chat-conversations-title"
    >
      <header class="chat-sidebar-heading">
        <h2 id="chat-conversations-title" class="conversation-heading">最近对话</h2>
        <button ref="sidebarClose" class="icon-button mobile-close" type="button" aria-label="关闭对话列表" @click="closeSidebar">
          <X aria-hidden="true" />
        </button>
      </header>
      <button class="new-chat-button" type="button" @click="createConversation">
        <Plus aria-hidden="true" /> 新建对话
      </button>
      <nav class="conversation-list" aria-label="最近对话">
        <div v-for="session in sessions" :key="session.id" class="conversation-row" :class="{ active: activeSession?.id === session.id }">
          <button
            class="conversation-open"
            type="button"
            :aria-current="activeSession?.id === session.id ? 'true' : undefined"
            :title="session.title || '新对话'"
            @click="openConversation(session.id)"
          >{{ session.title || '新对话' }}</button>
          <button class="conversation-delete icon-button" type="button" :aria-label="`删除${session.title || '新对话'}`" @click="removeConversation(session)">
            <X aria-hidden="true" />
          </button>
        </div>
        <p v-if="!sessions.length && !initializing" class="sidebar-empty">当前没有对话</p>
      </nav>
    </aside>

    <section class="chat-main" aria-labelledby="chat-title" :inert="sidebarOpen || (showEvidence && overlayDetails)">
      <header class="chat-topbar chat-column">
        <button ref="mobileMenu" class="icon-button mobile-menu" type="button" aria-label="打开对话列表" :aria-expanded="sidebarOpen" aria-controls="chat-conversations" @click="openSidebar">
          <PanelLeft aria-hidden="true" />
        </button>
        <h1 id="chat-title" :title="activeSession?.title">{{ activeSession?.title || '新对话' }}</h1>
      </header>

      <div ref="messageScroller" class="chat-message-scroll" @scroll="onScroll">
        <div v-if="initializing" class="chat-empty-state chat-column" role="status">正在打开对话…</div>
        <section v-else-if="!messages.length" class="chat-empty-state chat-column" aria-labelledby="chat-empty-title">
          <h2 id="chat-empty-title">示例问题</h2>
          <ul class="chat-suggestions" aria-label="示例问题">
            <li v-for="suggestion in suggestedQuestions" :key="suggestion">
              <button type="button" @click="useSuggestion(suggestion)">
                {{ suggestion }} <ArrowDown aria-hidden="true" />
              </button>
            </li>
          </ul>
        </section>

        <ol v-else class="chat-message-list chat-column" aria-label="对话消息" aria-live="polite">
          <li v-for="message in messages" :key="message.id" class="chat-message" :class="[`message-${message.role}`, `message-${message.status}`]">
            <article class="message-body" :aria-label="message.role === 'user' ? '你的问题' : 'CardioAtlas 回答'">
              <header class="message-header">
                <template v-if="message.role === 'user'">
                  <UserRound aria-hidden="true" />
                  <strong>你</strong>
                </template>
                <template v-else>
                  <HeartPulse aria-hidden="true" />
                  <strong>CardioAtlas AI</strong>
                  <span v-if="message.status === 'pending'" class="answer-status" role="status">{{ loadingStage || '正在整理回答' }}</span>
                  <span v-else-if="message.status === 'completed' && message.snapshot && message.snapshot.answerMode !== 'model'" class="answer-status">{{ evidenceMode(message.snapshot) }}</span>
                </template>
              </header>
              <p v-if="message.content" class="message-content">{{ message.content }}<span v-if="message.status === 'completed' && message.snapshot?.answerMode === 'model' && answerReferences(message.snapshot).length" class="inline-references">
                <button
                  v-for="reference in answerReferences(message.snapshot)"
                  :key="reference.number"
                  type="button"
                  :aria-label="`查看引用 ${reference.number}`"
                  @click="openDetails(message, 'sources', $event, reference.number)"
                >[{{ reference.number }}]</button>
              </span></p>
              <p v-if="message.snapshot?.safetyNotice && message.snapshot.answerMode !== 'model' && message.snapshot.safetyNotice !== generalBoundary" class="message-safety-note">{{ message.snapshot.safetyNotice }}</p>
              <div v-if="message.role === 'assistant' && message.status === 'completed' && message.snapshot" class="message-actions">
                <button v-if="message.content" class="icon-button" type="button" :aria-label="copiedMessageId === message.id ? '已复制回答' : '复制回答'" :title="copiedMessageId === message.id ? '已复制回答' : '复制回答'" @click="copyAnswer(message)">
                  <Check v-if="copiedMessageId === message.id" aria-hidden="true" />
                  <Copy v-else aria-hidden="true" />
                </button>
                <button v-if="message.snapshot.evidence.length" class="detail-action" type="button" @click="openDetails(message, 'sources', $event)">
                  <BookOpen aria-hidden="true" />
                  {{ answerReferences(message.snapshot).length ? `查看来源（${answerReferences(message.snapshot).length}）` : '检索资料' }}
                </button>
                <button v-if="relatedEntities(message).length || relatedGraphEdges(message).length || visualLinks(message).length" class="detail-action" type="button" @click="openDetails(message, 'graph', $event)">
                  <Network aria-hidden="true" /> 关联图谱
                </button>
              </div>
              <button v-if="message.role === 'assistant' && message.status === 'failed'" class="detail-action retry-message" type="button" :disabled="loading" @click="retryFor(message)">重试这一轮</button>
            </article>
          </li>
        </ol>
      </div>

      <footer class="chat-compose-area">
        <div class="chat-column">
          <p v-if="error" class="chat-error-banner" role="alert">
            <span>{{ error }}</span>
            <button class="icon-button" aria-label="关闭错误提示" type="button" @click="error = ''"><X aria-hidden="true" /></button>
          </p>
          <p id="chat-boundary" class="chat-boundary-note">仅供学习，不提供个人诊断、分诊或治疗建议。疑似急症请联系当地急救服务。</p>
          <details class="chat-privacy">
            <summary id="chat-privacy">请勿输入个人健康资料。问题和检索资料可能发送给已配置的大模型服务。</summary>
            <p>请勿粘贴姓名、病历或检查报告。对话只保留在当前服务的内存中，服务重启或会话过期后清除。</p>
          </details>
          <form class="chat-composer" aria-label="提问" @submit.prevent="handleSubmit">
            <label class="sr-only" for="chat-question">输入问题</label>
            <textarea
              id="chat-question"
              class="chat-question-input"
              ref="textarea"
              v-model="question"
              rows="1"
              :maxlength="maxQuestionLength"
              placeholder="输入你想了解的心脏知识"
              aria-describedby="chat-boundary chat-privacy chat-input-help"
              :disabled="initializing"
              @keydown="handleComposerKeydown"
            />
            <div class="composer-actions">
              <small v-if="question.length >= maxLengthWarning" class="composer-count">{{ question.length }} / {{ maxQuestionLength }}</small>
              <span id="chat-input-help" class="sr-only">最多 {{ maxQuestionLength }} 个字符。使用键盘时，Enter 发送，Shift+Enter 换行。</span>
              <button v-if="loading" class="icon-button composer-stop" type="button" :title="stopping ? '正在停止…' : '停止生成'" :aria-label="stopping ? '正在停止' : '停止生成'" :disabled="stopping" @click="stopGeneration">
                <Square aria-hidden="true" />
              </button>
              <button v-else class="icon-button composer-send" type="submit" aria-label="发送" title="发送（Enter）" :disabled="!question.trim() || initializing">
                <ArrowUp aria-hidden="true" />
              </button>
            </div>
          </form>
        </div>
      </footer>
    </section>

    <aside v-if="!overlayDetails || (showEvidence && panelMessage)" id="chat-details" ref="detailPanel" class="chat-details" :class="{ 'chat-details-expanded': showEvidence }" aria-labelledby="chat-detail-title">
      <header class="detail-header">
        <h2 id="chat-detail-title">{{ showEvidence ? (detailView === 'sources' ? '引用与证据' : '关联图谱') : '本轮资料' }}</h2>
        <button v-if="showEvidence" ref="detailClose" class="icon-button" type="button" aria-label="关闭详情" @click="closeDetails"><X aria-hidden="true" /></button>
      </header>

      <template v-if="!showEvidence">
        <template v-if="panelMessage && (overviewSources.length || hasGraphDetails)">
          <section v-if="overviewSources.length" class="overview-section detail-section">
            <div class="overview-heading">
              <h3><BookOpen aria-hidden="true" /> {{ selectedReferences.length ? '引用来源' : '检索资料' }}</h3>
              <button class="overview-action" type="button" data-overview-action="sources" aria-label="查看全部来源资料" @click="openDetails(panelMessage, 'sources', $event)">
                全部 <ChevronRight aria-hidden="true" />
              </button>
            </div>
            <ul class="overview-sources">
              <li v-for="({ evidence, number }, index) in overviewSources" :key="evidence.chunkId">
                <button
                  class="overview-source"
                  type="button"
                  :data-overview-action="`source-${index}`"
                  @click="openDetails(panelMessage, 'sources', $event, number)"
                >
                  <span v-if="number" class="reference-number">[{{ number }}]</span>
                  <span class="overview-source-text">
                    <strong>{{ evidence.title || evidence.sourceTitle || '检索资料' }}</strong>
                    <small v-if="evidence.url">{{ sourceHost(evidence.url) }}</small>
                  </span>
                  <ChevronRight aria-hidden="true" />
                </button>
              </li>
            </ul>
          </section>
          <section v-if="hasGraphDetails" class="overview-section detail-section">
            <div class="overview-heading">
              <h3><Network aria-hidden="true" /> 关联图谱</h3>
              <button class="overview-action" type="button" data-overview-action="graph" aria-label="查看本轮关联图谱详情" @click="openDetails(panelMessage, 'graph', $event)">
                详情 <ChevronRight aria-hidden="true" />
              </button>
            </div>
            <ul v-if="selectedGraphEdges.length" class="graph-relations overview-relations">
              <li v-for="edge in overviewGraphEdges" :key="edge.id">
                <RouterLink :to="{ path: '/graph', query: { entityId: edge.fromId } }">{{ edge.fromLabel }}</RouterLink>
                <span>{{ relationLabel(edge.type) }}</span>
                <RouterLink :to="{ path: '/graph', query: { entityId: edge.toId } }">{{ edge.toLabel }}</RouterLink>
              </li>
            </ul>
            <ul v-else-if="selectedGraphEntities.length" class="graph-entities">
              <li v-for="entity in selectedGraphEntities.slice(0, 5)" :key="entity.id">
                <RouterLink :to="{ path: '/atlas', query: { entityId: entity.id } }">{{ entity.label }}</RouterLink>
              </li>
            </ul>
            <ul v-else class="graph-entities">
              <li v-for="action in selectedVisualLinks.slice(0, 2)" :key="action.label"><RouterLink :to="action.to">{{ action.label }}</RouterLink></li>
            </ul>
          </section>
        </template>
        <p v-else class="detail-note" role="status">{{ overviewStatus }}</p>
      </template>
      <template v-else-if="detailView === 'sources'">
        <p v-if="selectedSnapshot?.answerMode === 'model'" class="detail-note">
          {{ selectedSnapshot.safetyNotice === modelBoundary ? '受控模型根据本轮检索证据整理回答。' : selectedSnapshot.safetyNotice }}
        </p>
        <ol v-if="selectedReferences.length" class="reference-list">
          <li
            v-for="{ number, evidence } in selectedReferences"
            :id="`chat-reference-${number}`"
            :key="evidence.chunkId"
            :class="{ 'reference-selected': selectedCitation === number }"
            tabindex="-1"
          >
            <h3><span class="reference-number">[{{ number }}]</span> {{ evidence.title || '引用资料' }}</h3>
            <p>{{ evidence.passage }}</p>
            <a v-if="evidence.url" :href="evidence.url" target="_blank" rel="noopener noreferrer">{{ evidence.sourceTitle || sourceHost(evidence.url) }} ↗</a>
          </li>
        </ol>
        <p v-if="!selectedReferences.length" class="detail-note">此回答没有可核对的引用编号。</p>
        <SourceList v-if="selectedSources.length" :source-ids="[]" :sources="selectedSources" label="来源详情" :show-internal-ids="false" />
        <details v-if="supportingEvidence.length" class="supporting-evidence" :open="!selectedReferences.length">
          <summary>{{ selectedReferences.length ? '其他检索资料' : '本次检索资料' }}（{{ supportingEvidence.length }}）</summary>
          <ul class="reference-list">
            <li v-for="evidence in supportingEvidence" :key="evidence.chunkId">
              <h3>{{ evidence.title || '检索资料' }}</h3>
              <p>{{ evidence.passage }}</p>
              <a v-if="evidence.url" :href="evidence.url" target="_blank" rel="noopener noreferrer">{{ evidence.sourceTitle || sourceHost(evidence.url) }} ↗</a>
            </li>
          </ul>
        </details>
      </template>
      <template v-else>
        <section v-if="selectedGraphEntities.length" class="detail-section">
          <h3>相关实体</h3>
          <ul class="graph-entities">
            <li v-for="entity in selectedGraphEntities" :key="entity.id">
              <RouterLink :to="{ path: '/atlas', query: { entityId: entity.id } }">{{ entity.label }}</RouterLink>
            </li>
          </ul>
        </section>
        <section v-if="selectedGraphEdges.length" class="detail-section">
          <h3>本轮图谱关系</h3>
          <ul class="graph-relations">
            <li v-for="edge in selectedGraphEdges" :key="edge.id">
              <RouterLink :to="{ path: '/graph', query: { entityId: edge.fromId } }">{{ edge.fromLabel }}</RouterLink>
              <span>{{ relationLabel(edge.type) }}</span>
              <RouterLink :to="{ path: '/graph', query: { entityId: edge.toId } }">{{ edge.toLabel }}</RouterLink>
            </li>
          </ul>
          <p v-if="selectedSnapshot?.subgraph?.graphVersion" class="detail-note graph-version">图谱版本 {{ selectedSnapshot.subgraph.graphVersion }}</p>
        </section>
        <p v-else class="detail-note">本轮未返回可展示的图谱关系。</p>
        <section v-if="selectedVisualLinks.length" class="detail-section">
          <h3>可视化探索</h3>
          <ul class="graph-entities">
            <li v-for="(action, index) in selectedVisualLinks" :key="index"><RouterLink :to="action.to">{{ action.label }}</RouterLink></li>
          </ul>
        </section>
      </template>
    </aside>

    <div v-if="sidebarOpen || (showEvidence && overlayDetails)" class="chat-backdrop" aria-hidden="true" @click="sidebarOpen ? closeSidebar() : closeDetails()"></div>
  </section>
</template>

<style scoped>
.chat-workspace {
  --chat-bg: var(--ca-bg-2);
  --chat-chrome: var(--ca-surface);
  --chat-raised: var(--ca-surface-3);
  --chat-line: var(--ca-line);
  --chat-ink: var(--ca-ink);
  --chat-muted: var(--ca-ink-3);
  --chat-link: var(--ca-accent-soft);
  --chat-gutter: var(--ca-workbench-content-gutter);
  --chat-measure: 46rem;
  --chat-sidebar-width: var(--ca-workbench-list-width);
  --chat-control-radius: var(--radius-sm);
  position: relative;
  display: grid;
  grid-template-columns: var(--chat-sidebar-width) minmax(0, 1fr) var(--ca-workbench-detail-width);
  grid-template-rows: minmax(0, 1fr);
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  color: var(--chat-ink);
  background: var(--chat-bg);
}
.chat-workspace button { font-family: inherit; }
.chat-workspace :is(button, a, summary):focus-visible { outline: 2px solid var(--ca-focus); outline-offset: 2px; }
.chat-workspace svg { width: 17px; height: 17px; flex: 0 0 auto; stroke-width: 1.75; }
.chat-column { width: min(calc(100% - 2 * var(--chat-gutter)), var(--chat-measure)); margin-inline: var(--chat-gutter) auto; }

.chat-sidebar {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  padding: var(--ca-workbench-rail-inset);
  border-right: 1px solid var(--chat-line);
  background: var(--chat-chrome);
}
.chat-sidebar-heading, .chat-topbar, .detail-header { display: flex; align-items: center; gap: 8px; }
.chat-sidebar-heading { justify-content: space-between; margin-bottom: var(--space-3); }
.new-chat-button, .conversation-open, .icon-button, .detail-action {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border: 0;
  border-radius: var(--chat-control-radius);
  color: var(--chat-muted);
  background: transparent;
  cursor: pointer;
}
.new-chat-button, .conversation-open { min-height: 36px; padding: 5px 9px; text-align: left; }
.new-chat-button {
  align-self: flex-start;
  flex: none;
  margin-bottom: var(--space-3);
  border: 1px solid var(--ca-line-strong);
  color: var(--ca-ink-2);
  font-size: .8125rem;
  font-weight: 600;
}
.icon-button { flex: 0 0 auto; width: 36px; min-height: 36px; padding: 0; justify-content: center; }
.icon-button svg { width: 18px; height: 18px; }
.new-chat-button:hover, .conversation-row:hover, .icon-button:hover:not(:disabled), .detail-action:hover { color: var(--chat-ink); background: var(--ca-surface-hover); }
.conversation-heading { margin: 0; font-size: 1.125rem; }
.conversation-list { display: grid; align-content: start; gap: 1px; min-height: 0; overflow: auto; padding: 3px; margin: -3px; }
.conversation-row { display: flex; align-items: center; min-width: 0; border-radius: 4px; }
.conversation-row.active { background: var(--ca-accent-surface); }
.chat-workspace .conversation-open {
  display: block;
  flex: 1;
  min-width: 0;
  overflow: hidden;
  color: var(--ca-ink-2);
  font-size: .8125rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.conversation-row.active .conversation-open { color: var(--chat-ink); font-weight: 600; }
.conversation-delete { width: 34px; min-height: 36px; opacity: 0; }
.conversation-row:hover .conversation-delete, .conversation-row:focus-within .conversation-delete { opacity: 1; }
.sidebar-empty { margin: 6px 9px; color: var(--chat-muted); font-size: .8125rem; }

.chat-main {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  min-width: 0;
  min-height: 0;
  padding-top: 17px;
}
.chat-topbar { min-height: 35px; padding-bottom: var(--space-2); border-bottom: 1px solid var(--chat-line); }
.chat-topbar h1 {
  margin: 0;
  min-width: 0;
  overflow: hidden;
  font-size: 1.125rem;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mobile-menu, .mobile-close { display: none; }
.chat-message-scroll { min-height: 0; overflow: auto; overscroll-behavior: contain; }
.chat-empty-state { display: grid; align-content: center; min-height: 100%; padding-block: var(--space-6); color: var(--chat-muted); }
.chat-empty-state h2 { margin: 0 0 var(--space-2); color: var(--chat-ink); font-size: 1rem; line-height: 1.45; }
.chat-suggestions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-2); max-width: 35rem; padding: 0; margin: 0; list-style: none; }
.chat-suggestions li { min-width: 0; }
.chat-suggestions button, .detail-action {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 34px;
  padding: 6px 8px;
  border: 0;
  border-radius: var(--chat-control-radius);
  color: var(--chat-link);
  background: transparent;
  font-size: .8125rem;
  text-align: left;
  cursor: pointer;
}
.chat-suggestions button {
  justify-content: space-between;
  width: 100%;
  min-height: 40px;
  padding-inline: 10px;
  background: var(--chat-chrome);
}
.chat-suggestions button:hover { color: var(--chat-ink); background: var(--ca-surface-hover); }
.chat-suggestions svg { width: 14px; height: 14px; }

.chat-message-list { display: grid; gap: var(--space-3); padding: var(--space-4) 0 var(--space-4); margin-block: 0; list-style: none; }
.chat-message, .message-body { min-width: 0; }
.message-body { display: grid; gap: var(--space-1); padding: 11px 13px; border-radius: var(--chat-control-radius); }
.message-user { justify-self: end; max-width: 85%; }
.message-user .message-body { background: var(--ca-accent-surface); }
.message-assistant .message-body { border: 1px solid var(--chat-line); background: var(--chat-chrome); }
.message-header { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 7px; }
.message-header strong { color: var(--ca-ink-2); font-size: .8125rem; font-weight: 650; }
.message-header svg { width: 15px; height: 15px; color: var(--chat-link); }
.message-user .message-header strong { color: var(--chat-link); }
.message-assistant .message-header strong { color: var(--chat-ink); }
.answer-status { color: var(--chat-muted); font-size: .75rem; }
.message-content {
  margin: 0;
  color: var(--chat-ink);
  font-size: .875rem;
  line-height: 1.75;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}
.message-safety-note { margin: 0; color: #e8d2ab; font-size: .8125rem; line-height: 1.6; }
.inline-references { display: inline; white-space: normal; margin-inline-start: .2em; }
.inline-references button {
  min-width: 26px;
  min-height: 26px;
  margin-inline: 1px;
  padding: 0 3px;
  border: none;
  border-radius: 5px;
  color: var(--chat-link);
  background: var(--chat-raised);
  font-size: .75rem;
  vertical-align: .08em;
  cursor: pointer;
}
.inline-references button:hover { background: var(--ca-accent-surface); }
.message-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 6px; margin-inline-start: -8px; }
.message-actions .icon-button { width: 34px; }
.message-actions svg { width: 16px; height: 16px; }
.retry-message { justify-self: start; }

.chat-compose-area {
  padding: var(--space-3) 0 max(var(--space-4), env(safe-area-inset-bottom));
  border-top: 1px solid var(--chat-line);
  background: var(--ca-surface-2);
}
.chat-boundary-note, .chat-privacy { margin: 0 0 4px; color: var(--chat-muted); font-size: .75rem; line-height: 1.5; overflow-wrap: anywhere; }
.chat-privacy { margin-bottom: 8px; }
.chat-privacy summary { width: fit-content; cursor: pointer; }
.chat-privacy p { margin: 4px 0 0; }
.chat-privacy:not([open]) > p { display: none; }
.chat-composer {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  column-gap: 8px;
  padding: 6px;
  border: 1px solid var(--ca-line-strong);
  border-radius: var(--chat-control-radius);
  background: var(--chat-chrome);
}
.chat-composer:focus-within { border-color: var(--ca-focus); box-shadow: 0 0 0 2px rgb(176 191 255 / 14%); }
.chat-workspace .chat-composer textarea {
  display: block;
  width: 100%;
  min-height: 36px;
  max-height: min(24dvh, 10rem);
  padding: 6px 7px;
  appearance: none;
  border: 0;
  border-radius: 0;
  outline: 0;
  box-shadow: none;
  color: var(--chat-ink);
  background: transparent;
  font: inherit;
  font-size: .875rem;
  line-height: 1.6;
  overflow-y: auto;
  resize: none;
}
.chat-composer textarea::placeholder { color: var(--chat-muted); }
.composer-actions { display: flex; align-items: center; gap: 6px; }
.composer-count { color: var(--chat-muted); font-size: .6875rem; font-variant-numeric: tabular-nums; white-space: nowrap; }
.composer-send, .composer-stop { width: 36px; min-height: 36px; }
.composer-send { color: white; background: var(--ca-accent); }
.icon-button.composer-send:hover:not(:disabled) { color: white; background: var(--ca-accent-hover); }
.composer-send:disabled, .composer-stop:disabled { color: var(--chat-muted); background: var(--chat-raised); cursor: not-allowed; }
.composer-stop { color: var(--chat-ink); background: var(--chat-chrome); }
.icon-button.composer-stop:hover:not(:disabled) { background: var(--ca-accent-surface); }
.composer-stop svg { width: 14px; height: 14px; fill: currentColor; }
.chat-error-banner { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 0 0 8px; padding: 4px 8px; border-radius: var(--chat-control-radius); color: #ffe1dc; background: #33212a; font-size: .8125rem; overflow-wrap: anywhere; }
.chat-error-banner .icon-button { color: inherit; }

.chat-details { min-width: 0; min-height: 0; overflow: auto; overscroll-behavior: contain; padding: 0 18px 18px; border-left: 1px solid var(--chat-line); color: var(--ca-ink-2); background: var(--chat-chrome); font-size: .8125rem; }
.detail-header { position: sticky; top: 0; z-index: 1; justify-content: space-between; min-height: 56px; margin-bottom: 12px; padding-block: 11px 8px; border-bottom: 1px solid var(--chat-line); background: var(--chat-chrome); }
.detail-header h2 { margin: 0; font-size: 1.125rem; }
.detail-note { margin: 0 0 10px; color: var(--chat-muted); font-size: .75rem; line-height: 1.55; }
.reference-list, .graph-entities, .graph-relations { margin: 0; padding: 0; list-style: none; }
.reference-list > li { padding: 12px 8px; border-bottom: 1px solid var(--chat-line); scroll-margin-block-start: 65px; overflow-wrap: anywhere; }
.reference-list .reference-selected { border-radius: var(--chat-control-radius); background: var(--chat-raised); }
.reference-list > li:focus { outline: 2px solid var(--ca-focus); outline-offset: -2px; }
.reference-list h3, .detail-section h3 { margin: 0; font-size: .875rem; }
.reference-list p { margin: 5px 0 8px; line-height: 1.65; }
.reference-number { color: var(--chat-link); font-size: .75rem; }
.chat-details a { color: var(--chat-link); text-underline-offset: 3px; }
.reference-list a { font-size: .8125rem; }
.supporting-evidence { margin-top: 12px; }
.supporting-evidence > summary { min-height: 38px; padding-block: 8px; cursor: pointer; }
.detail-section { margin-bottom: 16px; padding-bottom: 14px; border-bottom: 1px solid var(--chat-line); }
.graph-entities { display: flex; flex-wrap: wrap; gap: 4px 12px; margin-top: 6px; }
.graph-entities a, .graph-relations a { display: inline-block; padding-block: 6px; }
.graph-relations { margin-top: 6px; }
.graph-relations li { display: flex; flex-wrap: wrap; align-items: baseline; column-gap: 6px; }
.graph-relations span { color: var(--chat-muted); }
.graph-version { margin: 6px 0 0; overflow-wrap: anywhere; }
.overview-section { margin-bottom: var(--space-3); padding-bottom: var(--space-3); }
.overview-section:last-child { border-bottom: 0; }
.overview-heading { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--space-1) var(--space-2); }
.overview-heading h3 { display: flex; align-items: center; gap: 7px; }
.overview-heading h3 svg { width: 15px; height: 15px; color: var(--chat-muted); }
.overview-action, .overview-source {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 32px;
  border: 0;
  border-radius: var(--chat-control-radius);
  color: var(--chat-link);
  background: transparent;
  font-size: .75rem;
  cursor: pointer;
}
.overview-action { padding: 4px 6px; }
.overview-action svg, .overview-source svg { width: 14px; height: 14px; }
.overview-action:hover, .overview-source:hover { background: var(--ca-surface-hover); }
.overview-sources { display: grid; gap: var(--space-1); margin: var(--space-1) 0 0; padding: 0; list-style: none; }
.overview-source {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: var(--space-2);
  width: 100%;
  padding: 8px;
  color: var(--ca-ink-2);
  background: var(--chat-bg);
  text-align: left;
}
.overview-source-text { grid-column: 2; display: grid; gap: 2px; overflow-wrap: anywhere; }
.overview-source-text strong { color: var(--chat-ink); font-size: .8125rem; }
.overview-source-text small { color: var(--chat-muted); font-size: .75rem; }
.overview-relations li + li { border-top: 1px solid var(--chat-line); }
.overview-relations a { padding-block: 7px; }
.chat-backdrop { position: absolute; z-index: 2; inset: 0; background: rgb(3 7 13 / 60%); }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }

@media (max-width: 1120px) {
  .chat-workspace { --chat-sidebar-width: clamp(180px, 23vw, 240px); grid-template-columns: var(--chat-sidebar-width) minmax(0, 1fr); }
  .chat-sidebar { padding: 14px 12px; }
  .chat-details { position: absolute; z-index: 3; inset: 0 0 0 auto; width: min(400px, 90vw); }
  .chat-details:not(.chat-details-expanded) { display: none; }
}

@media (max-width: 760px) {
  .chat-workspace { --chat-gutter: var(--space-4); grid-template-columns: minmax(0, 1fr); }
  .chat-sidebar { position: absolute; z-index: 3; inset: 0 auto 0 0; visibility: hidden; width: min(280px, 88vw); }
  .chat-sidebar.sidebar-open { visibility: visible; }
  .mobile-menu, .mobile-close { display: inline-flex; }
  .mobile-menu { margin-inline-start: -8px; }
  .chat-details { width: min(400px, 100%); border-left: none; }
  .conversation-delete { opacity: 1; }
  .chat-main { padding-top: 0; }
  .chat-topbar { min-height: 48px; padding-bottom: 0; }
  .chat-topbar h1 { font-size: 1rem; }
  .chat-empty-state { padding-block: var(--space-4); }
  .chat-suggestions { grid-template-columns: 1fr; }
  .chat-suggestions button { min-height: 44px; }
  .chat-workspace .chat-composer textarea { font-size: 1rem; }
  .composer-send, .composer-stop { width: 44px; min-height: 44px; }
  .mobile-menu, .mobile-close { width: 44px; min-height: 44px; }
  .chat-compose-area { padding-block: var(--space-2) max(var(--space-2), env(safe-area-inset-bottom)); }
}

@media (pointer: coarse) {
  .conversation-delete { opacity: 1; }
}
</style>

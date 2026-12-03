<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { ArrowDown, ArrowUp, BookOpen, Check, Copy, HeartPulse, Network, PanelLeft, Pencil, Plus, Square, X } from '@lucide/vue'
import { RouterLink } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import SourceList from '../components/SourceList.vue'
import {
  cancelChatTurn,
  createChatSession,
  deleteChatSession,
  getChatClientId,
  getChatSession,
  listChatSessions,
  renameChatSession,
  streamChatMessage,
} from '../api/chat'
import type { ChatMessage, ChatSession } from '../api/chat'
import { getNeighborhood, getVisualManifest, listEntities } from '../api/graph'
import type { Entity, ExplainResult, GraphEdge, GraphView } from '../api/graph'
import { groupChatSessions, isCurrentTurn, selectionForSession } from '../lib/chatPresentation.mjs'
import { isUrgentSymptomDescription, matchSymptomTopics } from '../lib/symptomTopicMatcher.mjs'
import { createMeshEntityIds, createVisualActionLinks } from '../lib/visualTargets.mjs'

type KnowledgeTab = 'sources' | 'graph' | 'visual'
type KnowledgeSelection = { sessionId: string; messageId: string; tab: KnowledgeTab; citationNumber?: number } | null
interface ActiveTurn { sessionId: string; clientMessageId: string; assistantMessageId: string; epoch: number; controller: AbortController; requestId?: string; user: ChatMessage; assistant: ChatMessage; completedMessage?: ChatMessage }
interface SymptomAssociationView { symptomId: string; graph: GraphView }
interface SymptomNavigationResult { topic: Entity; matchedTerm: string; association?: SymptomAssociationView; loading: boolean; error?: string }

const ChatSubgraph = defineAsyncComponent(() => import('../components/assistant/ChatSubgraph.vue'))
const sessions = ref<ChatSession[]>([])
const activeSession = ref<ChatSession | null>(null)
const question = ref('')
const symptomTopics = ref<Entity[]>([])
const symptomTopicsLoading = ref(false)
const symptomResultsByMessage = ref<Record<string, SymptomNavigationResult[]>>({})
const localInputNotice = ref('')
const loading = ref(false)
const stopping = ref(false)
const loadingStage = ref('')
const statusAnnouncement = ref('')
const error = ref('')
const knowledgeSelection = ref<KnowledgeSelection>(null)
const detailPanel = ref<HTMLElement | null>(null)
const detailClose = ref<HTMLButtonElement | null>(null)
const mobileMenu = ref<HTMLButtonElement | null>(null)
const sidebarClose = ref<HTMLButtonElement | null>(null)
const workspace = ref<HTMLElement | null>(null)
const sidebar = ref<HTMLElement | null>(null)
const compact = ref(false)
const overlayDetails = ref(false)
const sidebarCollapsed = ref(false)
const sidebarOpen = ref(false)
const initializing = ref(true)
const approvedEntityIds = ref(new Set<string>())
const approvedEntityLabels = ref(new Map<string, string>())
const approvedMeshIds = ref(new Set<string>())
const approvedSceneIds = ref(new Set<string>())
const textarea = ref<HTMLTextAreaElement | null>(null)
const messageScroller = ref<HTMLElement | null>(null)
const detailTrigger = ref<HTMLElement | null>(null)
const copiedMessageId = ref('')
const nearBottom = ref(true)
const renamingSessionId = ref('')
const renameDraft = ref('')
const sessionsExpanded = ref(false)
const maxQuestionLength = 4000
const generalBoundary = '仅供一般知识学习，不用于个人诊断、分诊或治疗决策。'
const modelBoundary = '受控模型只整理本次检索证据；不提供个人诊断、分诊或治疗建议。'
const urgentSymptomNotice = '如果你或他人现在出现明显胸痛或胸部压迫、严重呼吸困难、晕厥、意识异常等疑似急症，请立即联系所在地急救服务，不要等待在线判断。系统不能判断病因或严重程度。'

const suggestedQuestions = [
  '心脏有哪四个腔？',
  '冠状动脉如何为心肌供血？',
  '心脏瓣膜怎样帮助血液单向流动？',
  '心电图和心脏超声有什么不同？',
  '胸部不适有哪些相关知识？',
]
const messages = computed(() => activeSession.value?.messages ?? [])
const composerText = question
const sessionGroups = computed(() => groupChatSessions(sessions.value))
const isEmpty = computed(() => !initializing.value && messages.value.length === 0)
const activeSelection = computed(() => selectionForSession(knowledgeSelection.value, activeSession.value?.id ?? ''))
const panelMessage = computed(() => activeSelection.value
  ? messages.value.find((message) => message.id === activeSelection.value?.messageId && message.snapshot)
  : undefined)
const selectedSnapshot = computed(() => panelMessage.value?.snapshot)
const selectedTab = computed(() => activeSelection.value?.tab ?? 'sources')
const selectedCitation = computed(() => activeSelection.value?.citationNumber ?? 0)
const selectedReferences = computed(() => answerReferences(selectedSnapshot.value))
const supportingEvidence = computed(() => selectedSnapshot.value?.evidence.filter((item) =>
  !selectedReferences.value.some(({ evidence }) => evidence.chunkId === item.chunkId),
) ?? [])
const selectedGraphEntities = computed(() => panelMessage.value ? relatedEntities(panelMessage.value) : [])
const selectedGraphEdges = computed(() => panelMessage.value ? relatedGraphEdges(panelMessage.value) : [])
const selectedVisualLinks = computed(() => panelMessage.value ? visualLinks(panelMessage.value) : [])
const selectedGraphView = computed<GraphView | undefined>(() => {
  const source = selectedSnapshot.value?.subgraph
  if (!source) return undefined
  const nodes = source.nodes.filter((node) => approvedEntityIds.value.has(node.id))
  const nodeIds = new Set(nodes.map((node) => node.id))
  const edges = selectedGraphEdges.value.filter((edge) => nodeIds.has(edge.fromId) && nodeIds.has(edge.toId))
  return { ...source, nodes: nodes.filter((node) => edges.some((edge) => edge.fromId === node.id || edge.toId === node.id)), edges }
})
const availableTabs = computed<KnowledgeTab[]>(() => {
  const tabs: KnowledgeTab[] = []
  if (selectedSnapshot.value?.evidence.length) tabs.push('sources')
  if (selectedGraphEdges.value.length || selectedGraphEntities.value.length) tabs.push('graph')
  if (selectedVisualLinks.value.length) tabs.push('visual')
  return tabs
})
const latestKnowledgeMessage = computed(() => [...messages.value].reverse().find((message) =>
  message.role === 'assistant' && message.status === 'completed' && message.snapshot && (
    message.snapshot.evidence.length || message.snapshot.relatedEntityIds.length || message.snapshot.visualActions.length
  ),
))
const selectedSources = computed(() => {
  const unique = new Map<string, { id: string; title: string; url: string; licenseNote: string; checkedAt?: string }>()
  for (const { evidence: item } of selectedReferences.value) {
    if (!item.sourceTitle) continue
    unique.set(item.sourceId, {
      id: item.sourceId,
      title: item.sourceTitle,
      url: safeHttpUrl(item.url) ?? '',
      licenseNote: item.sourceLicenseNote ?? '来源许可信息未记录',
      checkedAt: item.sourceCheckedAt,
    })
  }
  return [...unique.values()]
})
const maxLengthWarning = 0.9 * maxQuestionLength

const draftBySession = new Map<string, string>()
const scrollBySession = new Map<string, number>()
const bottomBySession = new Map<string, boolean>()
let activeTurn = ref<ActiveTurn | null>(null)
let turnEpoch = 0
let navigationEpoch = 0
let navigationController: AbortController | null = null
let initializeController: AbortController | null = null
let symptomCatalogController: AbortController | null = null
let copyResetTimer: number | undefined
let composerObserver: ResizeObserver | undefined
let composerWidth = 0
let workspaceObserver: ResizeObserver | undefined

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

function newMessageId(): string { return crypto.randomUUID() }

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

function safeHttpUrl(value?: string): string | undefined {
  if (!value) return undefined
  try {
    const url = new URL(value)
    return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : undefined
  } catch {
    return undefined
  }
}

function sourceHost(url: string): string {
  try { return new URL(url).hostname.replace(/^www\./, '') } catch { return '来源链接' }
}

function makeLocalMessage(role: ChatMessage['role'], content: string, status: ChatMessage['status'], id = newMessageId()): ChatMessage {
  return { id, role, content, status, createdAt: new Date().toISOString(), revision: 1 }
}

function rememberSession(session: ChatSession) {
  sessions.value = [session, ...sessions.value.filter((item) => item.id !== session.id)]
    .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
}

function rememberActiveView() {
  const id = activeSession.value?.id
  if (!id) return
  draftBySession.set(id, isPrivateInput(question.value) ? '' : question.value)
  if (messageScroller.value) scrollBySession.set(id, messageScroller.value.scrollTop)
  bottomBySession.set(id, nearBottom.value)
}

function activateSession(session: ChatSession) {
  rememberActiveView()
  localInputNotice.value = ''
  activeSession.value = session
  question.value = draftBySession.get(session.id) ?? ''
  knowledgeSelection.value = null
  error.value = ''
  rememberSession(session)
  void loadSessionSymptomAssociations(session)
  void nextTick(() => {
    resizeComposer()
    const scroller = messageScroller.value
    if (!scroller) return
    const saved = scrollBySession.get(session.id)
    if (saved === undefined) {
      nearBottom.value = true
      scroller.scrollTop = scroller.scrollHeight
    } else {
      scroller.scrollTop = Math.min(saved, Math.max(0, scroller.scrollHeight - scroller.clientHeight))
      nearBottom.value = bottomBySession.get(session.id) ?? false
    }
  })
}

async function reloadSessionList(signal?: AbortSignal) {
  const result = await listChatSessions(signal)
  sessions.value = result.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
}

let destinationsPromise: Promise<void> | null = null

async function loadAllowedDestinations(signal?: AbortSignal) {
  if (destinationsPromise) return destinationsPromise
  destinationsPromise = (async () => {
    const loadEntities = async () => {
      const entities: Awaited<ReturnType<typeof listEntities>>['data']['items'] = []
      let page = 1
      let total = Number.POSITIVE_INFINITY
      while (entities.length < total && page <= 100) {
        const response = await listEntities({ page, size: 100 }, signal)
        entities.push(...response.data.items)
        total = response.data.total
        if (!response.data.items.length) break
        page += 1
      }
      return entities
    }
    const [entities, visual] = await Promise.allSettled([loadEntities(), getVisualManifest(signal)])
    if (entities.status === 'fulfilled') {
      approvedEntityIds.value = new Set(entities.value.map((entity) => entity.id))
      approvedEntityLabels.value = new Map(entities.value.map((entity) => [entity.id, entity.zhName]))
    }
    if (visual.status === 'fulfilled') {
      approvedMeshIds.value = createMeshEntityIds(visual.value.data.meshMappings)
      approvedSceneIds.value = new Set(visual.value.data.sceneIds)
    }
  })().catch(() => {
    destinationsPromise = null
  })
  return destinationsPromise
}

async function loadSymptomTopics(signal?: AbortSignal) {
  if (symptomTopics.value.length || symptomTopicsLoading.value) return
  symptomCatalogController?.abort()
  const controller = signal ? undefined : new AbortController()
  symptomCatalogController = controller ?? null
  symptomTopicsLoading.value = true
  try {
    const response = await listEntities({ kind: 'symptom', page: 1, size: 100 }, signal ?? controller?.signal)
    symptomTopics.value = response.data.items.filter((item) =>
      item.kind === 'symptom' && item.id.startsWith('symptom.') && item.sourceIds.length > 0,
    )
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') return
    // The regular question flow remains available if the symptom catalog is offline.
  } finally {
    symptomTopicsLoading.value = false
  }
}

async function initialize() {
  initializeController?.abort()
  const controller = new AbortController()
  initializeController = controller
  const epoch = ++navigationEpoch
  initializing.value = true
  error.value = ''
  getChatClientId()
  try {
    await Promise.all([
      reloadSessionList(controller.signal),
      loadAllowedDestinations(),
      loadSymptomTopics(),
    ])
    if (epoch !== navigationEpoch || controller.signal.aborted) return
    const session = sessions.value.length
      ? await getChatSession(sessions.value[0].id, controller.signal)
      : await createChatSession(controller.signal)
    if (epoch !== navigationEpoch || controller.signal.aborted) return
    activateSession(session)
  } catch (cause) {
    if (controller.signal.aborted) return
    error.value = cause instanceof Error ? cause.message : '无法连接对话服务'
  } finally {
    if (epoch === navigationEpoch) initializing.value = false
  }
}

function beginNavigation() {
  navigationController?.abort()
  initializeController?.abort()
  initializing.value = false
  navigationController = new AbortController()
  return { epoch: ++navigationEpoch, signal: navigationController.signal }
}

async function createConversation() {
  const navigation = beginNavigation()
  if (activeTurn.value) await stopGeneration()
  if (navigation.epoch !== navigationEpoch) return
  error.value = ''
  sidebarOpen.value = false
  knowledgeSelection.value = null
  try {
    const session = await createChatSession(navigation.signal)
    if (navigation.epoch !== navigationEpoch || navigation.signal.aborted) return
    sidebarCollapsed.value = false
    activateSession(session)
    initializing.value = false
    // Initial loads are aborted when a new conversation starts; retry them here
    // so entity/symptom destinations are available in the new conversation.
    void loadAllowedDestinations()
    void loadSymptomTopics()
    await nextTick()
    textarea.value?.focus()
  } catch (cause) {
    if (!navigation.signal.aborted) error.value = cause instanceof Error ? cause.message : '无法新建对话'
  }
}

async function openConversation(id: string) {
  if (activeSession.value?.id === id) {
    if (compact.value) await closeSidebar()
    else sidebarCollapsed.value = true
    return
  }
  const navigation = beginNavigation()
  if (activeTurn.value) await stopGeneration()
  if (navigation.epoch !== navigationEpoch) return
  error.value = ''
  try {
    const session = await getChatSession(id, navigation.signal)
    if (navigation.epoch !== navigationEpoch || navigation.signal.aborted) return
    activateSession(session)
    initializing.value = false
    sidebarOpen.value = false
  } catch (cause) {
    if (!navigation.signal.aborted) error.value = cause instanceof Error ? cause.message : '无法打开该对话'
  }
}

async function renameConversation(session: ChatSession) {
  const title = renameDraft.value.trim()
  if (!title || !renamingSessionId.value) return
  if (isPrivateInput(title)) {
    renameDraft.value = ''
    error.value = '对话名称请勿包含个人症状、病史或身份信息。'
    return
  }
  try {
    const updated = await renameChatSession(session.id, title)
    rememberSession(updated)
    if (activeSession.value?.id === updated.id) activeSession.value = updated
    renamingSessionId.value = ''
    renameDraft.value = ''
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '无法重命名对话'
  }
}

async function removeConversation(session: ChatSession) {
  try {
    await ElMessageBox.confirm(
      '此操作会删除该会话及其保存的记录，且无法恢复。',
      `删除“${session.title || '新对话'}”？`,
      {
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        type: 'warning',
        customClass: 'chat-confirm',
        confirmButtonClass: 'chat-confirm__delete',
        closeOnClickModal: false,
        distinguishCancelAndClose: true,
      },
    )
  } catch {
    return
  }
  const wasActive = activeSession.value?.id === session.id
  beginNavigation()
  try {
    if (wasActive && activeTurn.value) await stopGeneration()
    await deleteChatSession(session.id)
    sessions.value = sessions.value.filter((item) => item.id !== session.id)
    draftBySession.delete(session.id)
    scrollBySession.delete(session.id)
    bottomBySession.delete(session.id)
    symptomResultsByMessage.value = Object.fromEntries(
      Object.entries(symptomResultsByMessage.value).filter(([key]) => !key.startsWith(`${session.id}:`)),
    )
    if (activeSession.value?.id === session.id) {
      knowledgeSelection.value = null
      activeSession.value = null
      question.value = ''
      const next = sessions.value[0]
      const replacement = beginNavigation()
      try {
        const nextSession = next
          ? await getChatSession(next.id, replacement.signal)
          : await createChatSession(replacement.signal)
        if (replacement.epoch === navigationEpoch && !replacement.signal.aborted) {
          activateSession(nextSession)
          initializing.value = false
        }
      } catch (cause) {
        if (!replacement.signal.aborted) error.value = cause instanceof Error ? cause.message : '无法打开其他对话'
      }
    }
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '无法删除对话'
  }
}

function startRename(session: ChatSession) {
  renamingSessionId.value = session.id
  renameDraft.value = session.title || ''
  void nextTick(() => document.getElementById(`rename-${session.id}`)?.focus())
}

function cancelRename() { renamingSessionId.value = ''; renameDraft.value = '' }

function retryFor(message: ChatMessage) {
  const index = messages.value.findIndex((item) => item.id === message.id)
  const previousUser = [...messages.value.slice(0, index)].reverse().find((item) => item.role === 'user')
  if (previousUser) void submitQuestion({ user: previousUser, assistant: message })
}

function onScroll() {
  const element = messageScroller.value
  if (!element) return
  nearBottom.value = element.scrollHeight - element.scrollTop - element.clientHeight < 100
  const id = activeSession.value?.id
  if (id) {
    scrollBySession.set(id, element.scrollTop)
    bottomBySession.set(id, nearBottom.value)
  }
}

async function scrollToBottom(force = false) {
  await nextTick()
  const element = messageScroller.value
  if (!element || (!force && !nearBottom.value)) return
  element.scrollTop = element.scrollHeight
  nearBottom.value = true
  const id = activeSession.value?.id
  if (id) {
    scrollBySession.set(id, element.scrollTop)
    bottomBySession.set(id, true)
  }
}

function applyDoneMessage(target: ChatMessage, completed?: ChatMessage) {
  if (!completed) {
    target.status = 'completed'
    if (!target.content && target.snapshot?.answer) target.content = target.snapshot.answer
    return
  }
  target.id = completed.id || target.id
  target.content = completed.content || target.content || completed.snapshot?.answer || target.snapshot?.answer || ''
  target.status = completed.status ?? 'completed'
  target.intent = completed.intent
  target.createdAt = completed.createdAt || target.createdAt
  target.revision = completed.revision || target.revision
  if (completed.snapshot) target.snapshot = completed.snapshot
}

function stageLabel(stage: string) {
  const labels: Record<string, string> = {
    safety_check: '正在理解问题',
    rewriting: '正在整理追问上下文',
    retrieving: '正在检索教学资料',
    generating: '正在整理回答',
    validating: '正在核对依据',
  }
  return labels[stage] ?? '正在处理问题'
}

async function submitQuestion(retry?: { user: ChatMessage; assistant: ChatMessage }) {
  const content = retry?.user.content ?? question.value.trim()
  if (!content || loading.value || initializing.value || !activeSession.value) return
  if (isPrivateInput(content)) {
    question.value = ''
    draftBySession.delete(activeSession.value.id)
    localInputNotice.value = '请勿输入姓名、联系方式、病历或检查报告。症状描述可以直接输入。'
    return
  }
  error.value = ''
  const session = activeSession.value
  const clientMessageId = retry?.user.id ?? newMessageId()
  let userMessage: ChatMessage
  if (!retry) {
    userMessage = makeLocalMessage('user', content, 'pending', clientMessageId)
    session.messages.push(userMessage)
    question.value = ''
  } else {
    userMessage = retry.user
    userMessage.status = 'pending'
  }
  const assistantMessage = retry?.assistant ?? reactive(makeLocalMessage('assistant', '', 'pending'))
  assistantMessage.status = 'pending'
  assistantMessage.content = ''
  assistantMessage.snapshot = undefined
  if (!retry) session.messages.push(assistantMessage)
  rememberSession(session)

  const turn: ActiveTurn = {
    sessionId: session.id,
    clientMessageId,
    assistantMessageId: assistantMessage.id,
    epoch: ++turnEpoch,
    controller: new AbortController(),
    user: userMessage,
    assistant: assistantMessage,
  }
  activeTurn.value = turn
  loading.value = true
  stopping.value = false
  loadingStage.value = '正在理解问题'
  statusAnnouncement.value = '正在处理问题'
  let isGenerating = false
  let displayVersion = 0
  let displayQueue: Promise<void> = Promise.resolve()
  const appendGeneratedText = (text: string) => {
    const version = displayVersion
    displayQueue = displayQueue.then(async () => {
      const characters = Array.from(text)
      for (let index = 0; index < characters.length; index += 2) {
        if (version !== displayVersion || !isCurrentTurn(activeTurn.value, turn)) return
        assistantMessage.content += characters.slice(index, index + 2).join('')
        void scrollToBottom()
        if (index + 2 < characters.length) await new Promise((resolve) => window.setTimeout(resolve, 25))
      }
    })
  }
  await scrollToBottom(true)
  try {
    await streamChatMessage(
      turn.sessionId,
      { clientMessageId, content, expectedVersion: session.version, webMode: false },
      {
        onAccepted: (event) => {
          if (!isCurrentTurn(activeTurn.value, turn)) return
          if (event.version !== undefined) session.version = event.version
          if (event.messageId) {
            assistantMessage.id = event.messageId
            turn.assistantMessageId = event.messageId
          }
          if (event.requestId) turn.requestId = event.requestId
        },
        onStage: (stage) => {
          if (!isCurrentTurn(activeTurn.value, turn)) return
          isGenerating = stage === 'generating' || (isGenerating && stage === 'validating')
          loadingStage.value = stageLabel(stage)
          statusAnnouncement.value = loadingStage.value
        },
        onReset: () => {
          if (!isCurrentTurn(activeTurn.value, turn)) return
          displayVersion++
          displayQueue = Promise.resolve()
          isGenerating = false
          assistantMessage.content = ''
        },
        onDelta: (text) => {
          if (!isCurrentTurn(activeTurn.value, turn)) return
          if (isGenerating) appendGeneratedText(text)
          else {
            assistantMessage.content += text
            void scrollToBottom()
          }
        },
        onEvidence: (snapshot) => {
          if (!isCurrentTurn(activeTurn.value, turn)) return
          assistantMessage.snapshot = snapshot
        },
        onDone: (message) => {
          if (!isCurrentTurn(activeTurn.value, turn)) return
          turn.completedMessage = message
        },
      },
      turn.controller.signal,
    )
    await displayQueue
    if (isCurrentTurn(activeTurn.value, turn)) {
      applyDoneMessage(assistantMessage, turn.completedMessage)
      userMessage.status = 'completed'
      statusAnnouncement.value = turn.completedMessage?.status === 'cancelled' ? '回答已停止' : '回答完成'
    }
    if (isCurrentTurn(activeTurn.value, turn)) {
      const latest = await getChatSession(turn.sessionId).catch(() => null)
      if (latest) {
        rememberSession(latest)
        void loadSessionSymptomAssociations(latest)
        if (activeSession.value?.id === turn.sessionId && isCurrentTurn(activeTurn.value, turn)) activeSession.value = latest
      }
    }
  } catch (cause) {
    if (!isCurrentTurn(activeTurn.value, turn) || (cause instanceof DOMException && cause.name === 'AbortError')) return
    displayVersion++
    error.value = cause instanceof TypeError
      ? '无法连接问答服务。请检查连接后重试这一轮。'
      : cause instanceof Error ? cause.message : '回答生成失败，请重试。'
    assistantMessage.status = 'failed'
    if (!assistantMessage.content) assistantMessage.content = '这条消息暂未收到回答。可以重试。'
    userMessage.status = 'failed'
    statusAnnouncement.value = '回答未完成，可以重试这一轮'
    const latest = await getChatSession(turn.sessionId).catch(() => null)
    if (latest) {
      rememberSession(latest)
      if (activeSession.value?.id === turn.sessionId && isCurrentTurn(activeTurn.value, turn) &&
        latest.messages.some((item) => item.role === 'assistant' && item.id === assistantMessage.id && item.status !== 'pending')) {
        activeSession.value = latest
      }
    }
  } finally {
    if (isCurrentTurn(activeTurn.value, turn)) {
      activeTurn.value = null
      loading.value = false
      loadingStage.value = ''
      stopping.value = false
      await scrollToBottom()
    }
  }
}

async function stopGeneration() {
  const turn = activeTurn.value
  if (!turn || stopping.value) return
  if (turn.completedMessage) {
    activeTurn.value = null
    turnEpoch += 1
    applyDoneMessage(turn.assistant, turn.completedMessage)
    turn.user.status = 'completed'
    loading.value = false
    loadingStage.value = ''
    statusAnnouncement.value = '回答完成'
    return
  }
  stopping.value = true
  loadingStage.value = '正在停止回答'
  statusAnnouncement.value = loadingStage.value
  activeTurn.value = null
  turnEpoch += 1
  turn.controller.abort()
  turn.assistant.status = 'cancelled'
  turn.assistant.content = turn.assistant.content || '已停止生成。'
  turn.user.status = 'cancelled'
  if (turn.requestId) {
    try {
      await cancelChatTurn(turn.sessionId, turn.requestId)
    } catch {
      error.value = '已停止当前页面的回答显示，但服务端取消状态暂未确认。请刷新该会话核对。'
    }
  }
  loading.value = false
  stopping.value = false
  loadingStage.value = ''
  statusAnnouncement.value = '回答已停止'
  let latest = await getChatSession(turn.sessionId).catch(() => null)
  for (let attempt = 0; attempt < 10 && latest?.messages.some((item) => item.id === turn.assistantMessageId && item.status === 'pending'); attempt++) {
    await new Promise((resolve) => window.setTimeout(resolve, 100))
    latest = await getChatSession(turn.sessionId).catch(() => null)
  }
  if (latest && !latest.messages.some((item) => item.id === turn.assistantMessageId && item.status === 'pending')) {
    rememberSession(latest)
    if (activeSession.value?.id === turn.sessionId) activeSession.value = latest
  } else if (latest) {
    error.value = '服务端仍在停止本轮回答，请稍后刷新会话。'
  }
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
}

function relationLabel(type: string) {
  const labels: Record<string, string> = {
    PART_OF: '属于', SUPPLIES: '供血给', AFFECTS: '影响', MAY_CONTRIBUTE_TO: '可能参与',
    MAY_PRESENT_WITH: '可能伴随', ILLUSTRATED_BY: '由示意图说明', ABOUT: '相关主题',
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

async function openDetails(message: ChatMessage, tab: KnowledgeTab, event: MouseEvent, number = 0) {
  if (!message.snapshot || !activeSession.value) return
  detailTrigger.value = event.currentTarget instanceof HTMLElement ? event.currentTarget : null
  const previousTop = messageScroller.value?.scrollTop ?? 0
  knowledgeSelection.value = { sessionId: activeSession.value.id, messageId: message.id, tab, citationNumber: number || undefined }
  await nextTick()
  if (messageScroller.value) messageScroller.value.scrollTop = nearBottom.value ? messageScroller.value.scrollHeight : previousTop
  if (number) {
    const item = detailPanel.value?.querySelector<HTMLElement>(`#chat-reference-${number}`)
    if (item) {
      item.focus({ preventScroll: true })
      item.scrollIntoView({ block: 'nearest' })
      return
    }
  }
  detailClose.value?.focus({ preventScroll: true })
}

async function openLatestKnowledge(event: MouseEvent) {
  const message = latestKnowledgeMessage.value
  if (!message) return
  const tab: KnowledgeTab = message.snapshot?.evidence.length ? 'sources'
    : message.snapshot?.relatedEntityIds.length ? 'graph' : 'visual'
  await openDetails(message, tab, event)
}

function toggleSidebar() {
  if (compact.value) {
    if (sidebarOpen.value) void closeSidebar()
    else void openSidebar()
  } else {
    sidebarCollapsed.value = !sidebarCollapsed.value
  }
}

async function closeDetails() {
  const trigger = detailTrigger.value
  knowledgeSelection.value = null
  await nextTick()
  if (trigger?.isConnected) trigger.focus({ preventScroll: true })
  else if (activeSession.value?.messages.length) {
    document.querySelector<HTMLElement>(`[data-message-id="${CSS.escape(activeSession.value.messages.at(-1)?.id ?? '')}"] button`)?.focus({ preventScroll: true })
  } else textarea.value?.focus({ preventScroll: true })
  detailTrigger.value = null
}

async function openSidebar() {
  if (knowledgeSelection.value && overlayDetails.value) await closeDetails()
  if (!compact.value) {
    sidebarCollapsed.value = false
    return
  }
  sidebarOpen.value = true
  await nextTick()
  sidebarClose.value?.focus()
}

async function closeSidebar() {
  sidebarOpen.value = false
  await nextTick()
  mobileMenu.value?.focus({ preventScroll: true })
}

function handleWorkspaceKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && !event.defaultPrevented && !event.isComposing) {
    if (sidebarOpen.value) { event.stopPropagation(); void closeSidebar(); return }
    if (knowledgeSelection.value && overlayDetails.value) { event.stopPropagation(); void closeDetails(); return }
  }
  if (event.key !== 'Tab') return
  const overlay = sidebarOpen.value ? sidebar.value : knowledgeSelection.value && overlayDetails.value ? detailPanel.value : null
  if (!overlay) return
  const focusable = [...overlay.querySelectorAll<HTMLElement>('button:not(:disabled), a[href], input:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])')]
    .filter((item) => item.getClientRects().length > 0)
  if (!focusable.length) return
  const first = focusable[0]
  const last = focusable[focusable.length - 1]
  if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus() }
  else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus() }
}

function useSuggestion(text: string) {
  question.value = text
  textarea.value?.focus()
}

// Only direct identifiers are blocked in the browser; symptom descriptions are
// handled by the server's clarification and non-diagnostic boundary.
function isPrivateInput(text: string): boolean {
  const value = text.trim()
  if (!value) return false
  return /姓名|电话|手机|地址|病历|检查报告|身份证|邮箱|住院号|就诊号|[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?:\+?\d[\d\s().-]{7,}\d)/i.test(value)
}

function submitComposer() {
  const content = question.value.trim()
  if (!content || loading.value || initializing.value || !activeSession.value) return
  if (isUrgentSymptomDescription(content)) {
    question.value = ''
    draftBySession.delete(activeSession.value.id)
    localInputNotice.value = urgentSymptomNotice
    return
  }
  localInputNotice.value = ''
  void submitQuestion()
}

function symptomResultKey(sessionId: string, messageId: string) {
  return `${sessionId}:${messageId}`
}

async function loadSessionSymptomAssociations(session: ChatSession) {
  await loadSymptomTopics()
  if (!symptomTopics.value.length) return
  for (let index = 1; index < session.messages.length; index++) {
    const message = session.messages[index]
    const prior = session.messages[index - 1]
    if (message.role !== 'assistant' || message.status !== 'completed' || prior.role !== 'user') continue
    const key = symptomResultKey(session.id, message.id)
    if (key in symptomResultsByMessage.value) continue
    const matches = matchSymptomTopics(prior.content, symptomTopics.value)
    symptomResultsByMessage.value = { ...symptomResultsByMessage.value, [key]: [] }
    if (!matches.length) continue
    const results = await Promise.all(matches.map(async (match): Promise<SymptomNavigationResult> => {
      try {
        const graph = (await getNeighborhood(match.topic.id, 2)).data
        const association: SymptomAssociationView = { symptomId: match.topic.id, graph }
        const sourced = graph.nodes.some((node) => node.id === match.topic.id)
        return { ...match, loading: false, association: sourced ? associationWithVerifiedEdges(association) : undefined }
      } catch {
        return { ...match, loading: false, error: '该主题的图谱关联暂不可用。' }
      }
    }))
    symptomResultsByMessage.value = { ...symptomResultsByMessage.value, [key]: results }
  }
}

function associationWithVerifiedEdges(association: SymptomAssociationView): SymptomAssociationView {
  const allowedIds = new Set([...approvedEntityIds.value, ...symptomTopics.value.map((item) => item.id)])
  const nodes = association.graph.nodes.filter((node) => allowedIds.has(node.id))
  const nodeIds = new Set(nodes.map((node) => node.id))
  const sourcesById = new Map(association.graph.sources.map((source) => [source.id, source]))
  const edges = association.graph.edges.filter((edge) =>
    edge.type === 'MAY_PRESENT_WITH' && edge.statementId &&
    nodeIds.has(edge.fromId) && nodeIds.has(edge.toId) && edge.sourceIds.length > 0 &&
    edge.sourceIds.every((sourceId) => sourcesById.has(sourceId)),
  )
  const linkedNodeIds = new Set(edges.flatMap((edge) => [edge.fromId, edge.toId]))
  return {
    ...association,
    graph: {
      ...association.graph,
      nodes: nodes.filter((node) => node.id === association.symptomId || linkedNodeIds.has(node.id)),
      edges,
      sources: association.graph.sources.filter((source) => edges.some((edge) => edge.sourceIds.includes(source.id))),
    },
  }
}

function symptomGraphEdges(result: SymptomNavigationResult): GraphEdge[] {
  return result.association?.graph.edges ?? []
}

function symptomNodeLabel(result: SymptomNavigationResult, id: string): string {
  return result.association?.graph.nodes.find((node) => node.id === id)?.label ?? id
}

function symptomEdgeSources(result: SymptomNavigationResult, edge: GraphEdge): string {
  const sources = result.association?.graph.sources ?? []
  return edge.sourceIds.map((id) => sources.find((source) => source.id === id)?.title).filter(Boolean).join(' · ')
}

function relationshipLabel(type: string): string {
  return type === 'MAY_PRESENT_WITH' ? '可能伴随' : '相关'
}

function resizeComposer() {
  const input = textarea.value
  if (!input) return
  const scrollTop = input.scrollTop
  input.style.height = 'auto'
  input.style.height = `${Math.min(input.scrollHeight, Math.min(window.innerHeight * .24, 192))}px`
  input.scrollTop = scrollTop
}

function handleComposerKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229 && !compact.value) {
    event.preventDefault()
    submitComposer()
  }
}

function updateLayout() {
  const wasOverlay = overlayDetails.value
  compact.value = window.matchMedia('(max-width: 760px)').matches
  sidebarOpen.value = false
  if (compact.value) sidebarCollapsed.value = false
  const width = workspace.value?.clientWidth ?? window.innerWidth
  const sidebarWidth = sidebarCollapsed.value && !compact.value ? 48 : compact.value ? 0 : 236
  overlayDetails.value = compact.value || width - sidebarWidth < 960
  if (!wasOverlay && overlayDetails.value && activeSelection.value && panelMessage.value) {
    void nextTick(() => detailClose.value?.focus({ preventScroll: true }))
  }
}

watch(question, (value) => {
  resizeComposer()
  const id = activeSession.value?.id
  if (id) draftBySession.set(id, isPrivateInput(value) ? '' : value)
}, { flush: 'post' })
watch(sidebarCollapsed, updateLayout)
onMounted(() => {
  void initialize()
  updateLayout()
  window.addEventListener('resize', updateLayout)
  if (textarea.value && typeof ResizeObserver !== 'undefined') {
    composerObserver = new ResizeObserver(([entry]) => {
      if (entry.contentRect.width === composerWidth) return
      composerWidth = entry.contentRect.width
      resizeComposer()
    })
    composerObserver.observe(textarea.value)
  }
  if (workspace.value && typeof ResizeObserver !== 'undefined') {
    workspaceObserver = new ResizeObserver(updateLayout)
    workspaceObserver.observe(workspace.value)
  }
})
onBeforeUnmount(() => {
  composerObserver?.disconnect()
  workspaceObserver?.disconnect()
  window.removeEventListener('resize', updateLayout)
  navigationController?.abort()
  initializeController?.abort()
  symptomCatalogController?.abort()
  if (copyResetTimer) window.clearTimeout(copyResetTimer)
  turnEpoch += 1
  activeTurn.value?.controller.abort()
})
</script>

<template>
  <section
    ref="workspace"
    class="chat-workspace"
    :data-sidebar="sidebarCollapsed ? 'collapsed' : 'expanded'"
    :data-panel-open="Boolean(activeSelection && panelMessage)"
    :data-overlay-details="overlayDetails"
    @keydown.capture="handleWorkspaceKeydown"
  >
    <aside
      id="chat-conversations"
      ref="sidebar"
      class="chat-sidebar"
      :class="{ 'sidebar-open': sidebarOpen }"
      :inert="(compact && !sidebarOpen) || (overlayDetails && Boolean(activeSelection && panelMessage))"
      :role="compact && sidebarOpen ? 'dialog' : undefined"
      :aria-modal="compact && sidebarOpen ? 'true' : undefined"
      aria-labelledby="chat-conversations-title"
    >
      <header class="chat-sidebar-heading">
        <h2 id="chat-conversations-title">最近对话</h2>
        <button ref="sidebarClose" class="icon-button mobile-close" type="button" aria-label="关闭对话列表" @click="closeSidebar">
          <X aria-hidden="true" />
        </button>
      </header>
      <button class="new-chat-button" type="button" @click="createConversation">
        <Plus aria-hidden="true" /> <span>新建对话</span>
      </button>
      <nav class="conversation-list" aria-label="对话列表">
        <section v-for="group in sessionGroups" :key="group.id" class="conversation-group" :aria-labelledby="`conversation-group-${group.id}`">
          <h3 :id="`conversation-group-${group.id}`">{{ group.label }}</h3>
          <div v-for="session in (sessionsExpanded ? group.sessions : group.sessions.slice(0, group.id === 'today' ? 6 : 3))" :key="session.id" class="conversation-row" :class="{ active: activeSession?.id === session.id }">
            <form v-if="renamingSessionId === session.id" class="conversation-rename" @submit.prevent="renameConversation(session)">
              <label class="sr-only" :for="`rename-${session.id}`">重命名对话</label>
              <input :id="`rename-${session.id}`" v-model="renameDraft" maxlength="120" :aria-label="`重命名${session.title || '对话'}`" @keydown.esc.stop.prevent="cancelRename" />
              <button class="icon-button" type="submit" aria-label="保存名称"><Check aria-hidden="true" /></button>
              <button class="icon-button" type="button" aria-label="取消重命名" @click="cancelRename"><X aria-hidden="true" /></button>
            </form>
            <template v-else>
              <button
                class="conversation-open"
                type="button"
                :aria-current="activeSession?.id === session.id ? 'page' : undefined"
                :title="session.title || '新对话'"
                @click="openConversation(session.id)"
              >{{ session.title || '新对话' }}</button>
              <div class="conversation-actions">
                <button class="conversation-rename-button icon-button" type="button" :aria-label="`重命名${session.title || '新对话'}`" @click="startRename(session)"><Pencil aria-hidden="true" /></button>
                <button class="conversation-delete icon-button" type="button" :aria-label="`删除${session.title || '新对话'}`" @click="removeConversation(session)"><X aria-hidden="true" /></button>
              </div>
            </template>
          </div>
        </section>
        <p v-if="!sessions.length && !initializing" class="sidebar-empty">当前没有对话</p>
        <button v-if="sessions.length > 6" class="session-more" type="button" @click="sessionsExpanded = !sessionsExpanded">
          {{ sessionsExpanded ? '收起对话' : '显示更多对话' }}
        </button>
      </nav>
      <p class="sidebar-retention">对话保存在本机，可随时删除</p>
    </aside>

    <section class="chat-main" aria-labelledby="chat-title" :inert="sidebarOpen || (overlayDetails && Boolean(activeSelection && panelMessage))">
      <header class="chat-topbar chat-reading-column">
        <button ref="mobileMenu" class="icon-button sidebar-toggle" type="button" :aria-label="compact ? '打开对话列表' : sidebarCollapsed ? '展开对话列表' : '折叠对话列表'" :aria-expanded="compact ? sidebarOpen : !sidebarCollapsed" aria-controls="chat-conversations" @click="toggleSidebar">
          <PanelLeft aria-hidden="true" />
        </button>
        <h1 id="chat-title" class="sr-only">智能问答</h1>
        <p class="chat-session-title" :title="activeSession?.title || '新对话'">{{ activeSession?.title || '新对话' }}</p>
        <button class="knowledge-trigger" type="button" :disabled="!latestKnowledgeMessage" :aria-expanded="Boolean(activeSelection)" @click="openLatestKnowledge">
          <BookOpen aria-hidden="true" /><span>本轮依据</span>
        </button>
      </header>

      <div ref="messageScroller" class="chat-message-scroll" @scroll="onScroll">
        <div v-if="initializing" class="chat-loading-state chat-reading-column" role="status">正在打开对话…</div>
        <section v-else-if="isEmpty" class="chat-empty-state chat-reading-column" aria-labelledby="chat-empty-title">
          <span class="chat-empty-mark" aria-hidden="true"><HeartPulse /></span>
          <h2 id="chat-empty-title">今天想了解什么心脏知识？</h2>
          <p>基于已收录的医学知识回答，并提供可核对的来源与相关知识关系。</p>
          <ul class="chat-suggestions" aria-label="建议问题">
            <li v-for="suggestion in suggestedQuestions" :key="suggestion">
              <button type="button" @click="useSuggestion(suggestion)">{{ suggestion }} <ArrowDown aria-hidden="true" /></button>
            </li>
          </ul>
        </section>

        <ol v-else class="chat-message-list chat-reading-column" aria-label="对话记录">
          <li v-for="message in messages" :key="message.id" class="chat-message" :class="[`message-${message.role}`, `message-${message.status}`]" :data-message-id="message.id">
            <article class="message-body" :aria-label="message.role === 'user' ? '你的问题' : '心脉图谱 回答'">
              <header v-if="message.role === 'assistant'" class="message-header">
                <HeartPulse aria-hidden="true" />
                <strong>心脉图谱</strong>
                <span v-if="message.status === 'pending'" class="answer-status">{{ activeTurn?.sessionId === activeSession?.id ? loadingStage : '正在处理回答' }}</span>
                <span v-else-if="message.status === 'cancelled'" class="answer-status">已停止</span>
                <span v-else-if="message.snapshot?.answerMode === 'clarification'" class="answer-status">需要补充信息</span>
              </header>
              <p v-if="message.content" class="message-content">{{ message.content }}<span v-if="message.status === 'completed' && message.snapshot?.answerMode === 'model' && answerReferences(message.snapshot).length" class="inline-references">
                <button v-for="reference in answerReferences(message.snapshot)" :key="reference.number" type="button" :aria-label="`查看引用 ${reference.number}`" @click="openDetails(message, 'sources', $event, reference.number)">[{{ reference.number }}]</button>
              </span></p>
              <div v-if="message.role === 'assistant' && activeSession && symptomResultsByMessage[symptomResultKey(activeSession.id, message.id)]?.length" class="message-symptom-links">
                <details v-for="result in symptomResultsByMessage[symptomResultKey(activeSession.id, message.id)]" :key="result.topic.id" class="symptom-inline-detail">
                  <summary>{{ result.topic.zhName }} · 关联知识</summary>
                  <p v-if="result.topic.summary" class="symptom-topic-summary">{{ result.topic.summary }}</p>
                  <ul v-if="symptomGraphEdges(result).length" class="symptom-graph-relations">
                    <li v-for="edge in symptomGraphEdges(result)" :key="edge.id">
                      <div class="symptom-relation-line">
                        <RouterLink :to="{ path: '/graph', query: { entityId: edge.fromId } }">{{ symptomNodeLabel(result, edge.fromId) }}</RouterLink>
                        <span>· {{ relationshipLabel(edge.type) }} ·</span>
                        <RouterLink :to="{ path: '/graph', query: { entityId: edge.toId } }">{{ symptomNodeLabel(result, edge.toId) }}</RouterLink>
                      </div>
                      <small>来源：{{ symptomEdgeSources(result, edge) }}</small>
                    </li>
                  </ul>
                  <p v-else class="symptom-association-note">{{ result.error || '当前主题没有可展示的来源支持关系。' }}</p>
                  <RouterLink class="navigator-link" :to="{ path: '/atlas', query: { entityId: result.topic.id } }">查看知识条目</RouterLink>
                </details>
              </div>
              <section v-if="message.role === 'assistant' && message.status === 'completed' && message.snapshot?.answerMode === 'excerpt' && message.snapshot.evidence.length" class="excerpt-answer" aria-label="检索到的医学知识资料摘录">
                <h3>本次检索到的资料摘录</h3>
                <blockquote v-for="(item, index) in message.snapshot.evidence.slice(0, 3)" :key="item.chunkId">
                  <p>{{ item.passage }}</p>
                  <cite><span v-if="answerReferences(message.snapshot).some(({ evidence }) => evidence.chunkId === item.chunkId)">[{{ answerReferences(message.snapshot).find(({ evidence }) => evidence.chunkId === item.chunkId)?.number }}] · </span>{{ item.title || item.sourceTitle || '医学知识资料' }}</cite>
                </blockquote>
              </section>
              <p v-if="message.snapshot?.safetyNotice && message.snapshot.answerMode !== 'model' && message.snapshot.safetyNotice !== generalBoundary" class="message-safety-note">{{ message.snapshot.safetyNotice }}</p>
              <div v-if="message.role === 'assistant' && message.status === 'completed' && message.snapshot" class="message-actions">
                <button v-if="message.content" class="icon-button" type="button" :aria-label="copiedMessageId === message.id ? '已复制回答' : '复制回答'" :title="copiedMessageId === message.id ? '已复制回答' : '复制回答'" @click="copyAnswer(message)">
                  <Check v-if="copiedMessageId === message.id" aria-hidden="true" /><Copy v-else aria-hidden="true" />
                </button>
                <button v-if="message.snapshot.evidence.length" class="detail-action" type="button" @click="openDetails(message, 'sources', $event)">
                  <BookOpen aria-hidden="true" />{{ answerReferences(message.snapshot).length ? `查看来源（${answerReferences(message.snapshot).length}）` : `检索资料（${message.snapshot.evidence.length}）` }}
                </button>
                <button v-if="relatedEntities(message).length || relatedGraphEdges(message).length" class="detail-action" type="button" @click="openDetails(message, 'graph', $event)"><Network aria-hidden="true" />关联图谱</button>
                <RouterLink v-for="(action, index) in visualLinks(message)" :key="`${action.label}-${index}`" class="detail-action" :to="action.to">{{ action.label }}</RouterLink>
              </div>
              <button v-if="message.role === 'assistant' && message.status === 'failed'" class="detail-action retry-message" type="button" :disabled="loading" @click="retryFor(message)">重试这一轮</button>
            </article>
          </li>
        </ol>
        <button v-if="!nearBottom && messages.length" class="scroll-latest" type="button" @click="scrollToBottom(true)"><ArrowDown aria-hidden="true" />回到最新消息</button>
      </div>

      <footer class="chat-compose-area">
        <div class="chat-reading-column">
          <p v-if="error" class="chat-error-banner" role="alert">
            <span>{{ error }}</span>
            <button v-if="!activeSession && !initializing" class="retry-connect" type="button" @click="initialize">重试连接</button>
            <button class="icon-button" aria-label="关闭错误提示" type="button" @click="error = ''"><X aria-hidden="true" /></button>
          </p>
          <p id="chat-boundary" class="chat-boundary-note">仅供学习，不提供个人诊断、分诊或治疗建议；疑似急症请联系当地急救服务。</p>
          <p v-if="localInputNotice" class="chat-error-banner" role="alert">{{ localInputNotice }}</p>
          <p id="chat-privacy-brief" class="chat-privacy-brief">可以描述症状，系统会先追问再给出相关知识；请勿输入姓名、联系方式、病历或检查报告。对话保存在本机，可随时删除；问题及资料可能发送给已配置的模型服务。</p>
          <form class="chat-composer" aria-label="提问" @submit.prevent="submitComposer()">
            <label class="sr-only" for="chat-question">输入问题</label>
            <textarea
              id="chat-question"
              ref="textarea"
              v-model="composerText"
              rows="1"
              :maxlength="maxQuestionLength"
              placeholder="输入心脏知识问题，或描述想了解的症状"
              aria-describedby="chat-boundary chat-privacy-brief chat-input-help"
              :disabled="initializing || !activeSession"
              @keydown="handleComposerKeydown"
            />
            <div class="composer-actions">
              <small v-if="composerText.length >= maxLengthWarning" class="composer-count">{{ composerText.length }} / {{ maxQuestionLength }}</small>
              <span id="chat-input-help" class="sr-only">最多 {{ maxQuestionLength }} 个字符。Enter 发送，Shift+Enter 换行。</span>
              <button v-if="loading" class="icon-button composer-stop" type="button" :title="stopping ? '正在停止…' : '停止回答'" :aria-label="stopping ? '正在停止' : '停止回答'" :disabled="stopping" @click="stopGeneration"><Square aria-hidden="true" /></button>
              <button v-else class="icon-button composer-send" type="submit" aria-label="发送" title="发送" :disabled="!composerText.trim() || initializing || !activeSession"><ArrowUp aria-hidden="true" /></button>
            </div>
          </form>
          <details class="chat-privacy-details">
            <summary>使用与隐私说明</summary>
            <p>对话保存在本机数据库，可在左侧删除。可以描述症状；请勿输入姓名、联系方式、病历或检查报告。此浏览器使用匿名标识访问对话。</p>
          </details>
        </div>
      </footer>
    </section>

    <aside
      v-if="activeSelection && panelMessage"
      id="chat-details"
      ref="detailPanel"
      class="chat-details"
      :role="overlayDetails ? 'dialog' : 'complementary'"
      :aria-modal="overlayDetails ? 'true' : undefined"
      aria-labelledby="chat-detail-title"
    >
      <header class="detail-header">
        <div>
          <h2 id="chat-detail-title">{{ selectedTab === 'sources' ? '引用与证据' : selectedTab === 'graph' ? '关联图谱' : '可视化探索' }}</h2>
          <p>{{ panelMessage.content.slice(0, 48) }}{{ panelMessage.content.length > 48 ? '…' : '' }}</p>
        </div>
        <button ref="detailClose" class="icon-button" type="button" aria-label="关闭知识详情" @click="closeDetails"><X aria-hidden="true" /></button>
      </header>
      <div class="detail-tabs" role="tablist" aria-label="知识详情类型">
        <button v-for="tab in availableTabs" :key="tab" :id="`detail-tab-${tab}`" type="button" role="tab" :aria-selected="selectedTab === tab" :aria-controls="'chat-detail-content'" @click="knowledgeSelection && (knowledgeSelection = { ...knowledgeSelection, tab })">
          {{ tab === 'sources' ? '来源' : tab === 'graph' ? '图谱' : '可视化' }}
        </button>
      </div>
      <section id="chat-detail-content" class="detail-content" role="tabpanel" :aria-labelledby="`detail-tab-${selectedTab}`">
        <template v-if="selectedTab === 'sources'">
          <p v-if="selectedSnapshot?.answerMode === 'model'" class="detail-note">{{ selectedSnapshot.safetyNotice === modelBoundary ? '以下内容来自本机医学知识库，模型只按这些片段整理，不是实时联网检索；末尾链接仅用于核对原始来源。' : selectedSnapshot.safetyNotice }}</p>
          <p v-else-if="selectedSnapshot?.answerMode === 'excerpt'" class="detail-note">以下内容由本机医学知识库检索返回，不是实时联网内容，也不代表模型生成的医学结论。</p>
          <ol v-if="selectedReferences.length" class="reference-list">
            <li v-for="{ number, evidence } in selectedReferences" :id="`chat-reference-${number}`" :key="evidence.chunkId" :class="{ 'reference-selected': selectedCitation === number }" tabindex="-1">
              <h3><span class="reference-number">[{{ number }}]</span> {{ evidence.title || '引用资料' }}<span class="reference-badge">本地资料</span></h3>
              <p>{{ evidence.passage }}</p>
              <p class="reference-source">原始来源：<a v-if="safeHttpUrl(evidence.url)" :href="safeHttpUrl(evidence.url)" :title="evidence.sourceTitle" target="_blank" rel="noopener noreferrer">{{ sourceHost(evidence.url) }} ↗</a><span v-else>未记录链接</span></p>
            </li>
          </ol>
          <p v-else class="detail-note">此回答没有可核对的引用编号。</p>
          <SourceList v-if="selectedSources.length" :source-ids="[]" :sources="selectedSources" label="来源详情" :show-internal-ids="false" safe-external-links />
          <details v-if="supportingEvidence.length" class="supporting-evidence" :open="!selectedReferences.length">
            <summary>{{ selectedReferences.length ? '本轮召回但未引用的资料' : '本次检索资料' }}（{{ supportingEvidence.length }}）</summary>
            <ul class="reference-list">
              <li v-for="evidence in supportingEvidence" :key="evidence.chunkId">
                <h3>{{ evidence.title || '检索资料' }}<span class="reference-badge">本地资料</span></h3><p>{{ evidence.passage }}</p>
                <p class="reference-source">原始来源：<a v-if="safeHttpUrl(evidence.url)" :href="safeHttpUrl(evidence.url)" :title="evidence.sourceTitle" target="_blank" rel="noopener noreferrer">{{ sourceHost(evidence.url) }} ↗</a><span v-else>未记录链接</span></p>
              </li>
            </ul>
          </details>
        </template>
        <template v-else-if="selectedTab === 'graph'">
          <p v-if="selectedGraphView?.graphVersion" class="detail-note graph-version">图谱版本 {{ selectedGraphView.graphVersion }}</p>
          <ChatSubgraph v-if="selectedGraphView?.edges.length" :graph="selectedGraphView" :relation-label="relationLabel" />
          <template v-else>
            <p class="detail-note">本轮未返回可展示的图谱关系。</p>
            <ul v-if="selectedGraphEntities.length" class="graph-entities">
              <li v-for="entity in selectedGraphEntities" :key="entity.id"><RouterLink :to="{ path: '/atlas', query: { entityId: entity.id } }">{{ entity.label }} · 查看百科</RouterLink></li>
            </ul>
          </template>
        </template>
        <template v-else>
          <p class="detail-note">仅显示本轮回答中通过白名单校验的真实可视化入口。</p>
          <ul class="graph-entities">
            <li v-for="(action, index) in selectedVisualLinks" :key="`${action.label}-${index}`"><RouterLink :to="action.to">{{ action.label }}</RouterLink></li>
          </ul>
        </template>
      </section>
    </aside>

    <div v-if="sidebarOpen || (activeSelection && overlayDetails)" class="chat-backdrop" aria-hidden="true" @click="sidebarOpen ? closeSidebar() : closeDetails()"></div>
    <p class="sr-only" role="status" aria-live="polite" aria-atomic="true">{{ statusAnnouncement }}</p>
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
  --chat-gutter: clamp(16px, 2.4vw, 32px);
  --chat-measure: 50rem;
  --chat-sidebar-width: 236px;
  --chat-detail-width: 360px;
  --chat-control-radius: var(--radius-sm);
  position: relative;
  display: grid;
  grid-template-columns: var(--chat-sidebar-width) minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr);
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  color: var(--chat-ink);
  background: var(--chat-bg);
}
.chat-workspace button, .chat-workspace input, .chat-workspace textarea { font-family: inherit; }
.chat-workspace :is(button, a, summary, input, textarea):focus-visible { outline: 2px solid var(--ca-focus); outline-offset: 2px; }
.chat-workspace svg { width: 17px; height: 17px; flex: 0 0 auto; stroke-width: 1.75; }
.chat-reading-column { width: min(calc(100% - 2 * var(--chat-gutter)), var(--chat-measure)); margin-inline: auto; }
.chat-sidebar {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  padding: 22px 14px 16px;
  border-right: 1px solid var(--chat-line);
  background: var(--chat-chrome);
}
.chat-sidebar-heading, .chat-topbar, .detail-header { display: flex; align-items: center; gap: 9px; }
.chat-sidebar-heading { justify-content: space-between; margin: 0 4px 16px; }
.chat-sidebar-heading h2 { margin: 0; color: var(--chat-ink); font-size: .9375rem; font-weight: 650; }
.new-chat-button, .conversation-open, .icon-button, .detail-action, .knowledge-trigger {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border: 0;
  border-radius: var(--chat-control-radius);
  color: var(--chat-muted);
  background: transparent;
  cursor: pointer;
}
.new-chat-button, .conversation-open { min-height: 38px; padding: 6px 9px; text-align: left; }
.new-chat-button {
  align-self: stretch;
  flex: none;
  min-height: 40px;
  margin: 0 2px 16px;
  color: var(--ca-ink-2);
  font-size: .8125rem;
  font-weight: 600;
}
.icon-button { flex: 0 0 auto; width: 36px; min-height: 36px; padding: 0; justify-content: center; }
.icon-button svg { width: 18px; height: 18px; }
.new-chat-button:hover, .conversation-row:hover, .icon-button:hover:not(:disabled), .detail-action:hover, .knowledge-trigger:hover:not(:disabled) { color: var(--chat-ink); background: var(--ca-surface-hover); }
.conversation-list { display: grid; align-content: start; gap: 14px; min-height: 0; overflow: auto; padding: 0 2px 4px; }
.conversation-group { display: grid; gap: 4px; min-width: 0; }
.conversation-group h3 { margin: 0 7px 3px; color: var(--chat-muted); font-size: .6875rem; font-weight: 600; }
.conversation-row { display: flex; align-items: center; min-width: 0; min-height: 38px; border-radius: 7px; }
.conversation-row.active { background: var(--ca-accent-surface); }
.conversation-open { display: block; flex: 1; min-width: 0; overflow: hidden; color: var(--ca-ink-2); font-size: .8125rem; text-overflow: ellipsis; white-space: nowrap; }
.conversation-row.active .conversation-open { color: var(--chat-ink); font-weight: 600; }
.conversation-actions { display: flex; flex: none; opacity: 0; }
.conversation-row:hover .conversation-actions, .conversation-row:focus-within .conversation-actions { opacity: 1; }
.conversation-actions .icon-button { width: 30px; min-height: 34px; }
.conversation-actions svg { width: 15px; height: 15px; }
.conversation-rename { display: flex; align-items: center; gap: 2px; width: 100%; padding-inline: 4px; }
.conversation-rename input { width: 100%; min-width: 0; min-height: 34px; padding: 4px 6px; border: 1px solid var(--ca-line-strong); border-radius: 5px; color: var(--chat-ink); background: var(--chat-bg); font-size: .8125rem; }
.conversation-rename .icon-button { width: 30px; min-height: 34px; }
.sidebar-empty { margin: 6px 9px; color: var(--chat-muted); font-size: .8125rem; }
.session-more { justify-self: start; min-height: 34px; padding: 4px 8px; border: 0; border-radius: 5px; color: var(--chat-link); background: transparent; font-size: .75rem; cursor: pointer; }
.session-more:hover { background: var(--ca-surface-hover); }
.sidebar-retention { margin: auto 6px 0; padding-top: 12px; color: var(--chat-muted); font-size: .6875rem; line-height: 1.5; }
.chat-workspace[data-sidebar="collapsed"] { --chat-sidebar-width: 0px; }
.chat-workspace[data-sidebar="collapsed"] .chat-sidebar { padding: 0; overflow: hidden; border: 0; }
.chat-workspace[data-sidebar="collapsed"] .chat-sidebar > * { visibility: hidden; }

.chat-main { display: grid; grid-column: 2; grid-template-rows: auto minmax(0, 1fr) auto; min-width: 0; min-height: 0; background: radial-gradient(ellipse at 50% 25%, rgb(82 147 171 / 7%), transparent 48%), var(--chat-bg); }
.chat-topbar { min-height: 54px; gap: 8px; }
.sidebar-toggle { width: 34px; min-height: 34px; color: var(--ca-ink-2); }
.sidebar-toggle svg { width: 17px; height: 17px; }
.chat-session-title { flex: 1; min-width: 0; margin: 0; overflow: hidden; color: var(--ca-ink-3); font-size: .75rem; text-overflow: ellipsis; white-space: nowrap; }
.knowledge-trigger { min-height: 34px; padding: 5px 8px; color: var(--chat-link); font-size: .75rem; white-space: nowrap; }
.knowledge-trigger svg { width: 15px; height: 15px; }
.knowledge-trigger:disabled { color: var(--chat-muted); cursor: not-allowed; opacity: .7; }
.mobile-close { display: none; }
.chat-message-scroll { position: relative; min-height: 0; overflow: auto; overscroll-behavior: contain; scrollbar-gutter: stable; }
.chat-loading-state { display: grid; min-height: 60%; place-items: center; color: var(--chat-muted); font-size: .875rem; }
.chat-empty-state { display: flex; min-height: 100%; flex-direction: column; align-items: flex-start; justify-content: center; padding-block: 28px; }
.chat-empty-mark { display: grid; width: 40px; height: 40px; margin-bottom: 18px; place-items: center; border-radius: var(--radius-card); color: var(--chat-link); background: var(--ca-accent-surface); box-shadow: 0 0 22px rgb(118 217 235 / 10%); }
.chat-empty-mark svg { width: 21px; height: 21px; }
.chat-empty-state h2 { margin: 0 0 6px; color: var(--chat-ink); font-size: 1.375rem; font-weight: 650; line-height: 1.35; }
.chat-empty-state > p { margin: 0 0 19px; color: var(--ca-ink-2); font-size: .875rem; line-height: 1.65; }
.chat-suggestions { display: flex; flex-wrap: wrap; gap: 5px 10px; max-width: 100%; padding: 0; margin: 0; list-style: none; }
.chat-suggestions li { min-width: 0; }
.chat-suggestions button { display: inline-flex; align-items: center; gap: 5px; min-height: 34px; padding: 5px 7px; border: 0; border-radius: 5px; color: var(--chat-link); background: transparent; font-size: .75rem; text-align: left; cursor: pointer; }
.chat-suggestions button:hover { color: var(--chat-ink); background: var(--ca-surface-hover); }
.chat-suggestions svg { width: 13px; height: 13px; }
.symptom-navigator { display: grid; align-content: start; gap: 12px; padding-block: 22px 30px; margin-inline: auto; }
.symptom-navigator-heading { display: flex; align-items: center; gap: 11px; }
.symptom-navigator-mark { display: grid; width: 38px; height: 38px; flex: none; place-items: center; border-radius: var(--radius-card); color: var(--chat-link); background: var(--ca-accent-surface); }
.symptom-navigator-mark svg { width: 20px; height: 20px; }
.symptom-navigator-heading h2 { margin: 0 0 3px; color: var(--chat-ink); font-size: 1.0625rem; font-weight: 650; }
.symptom-navigator-heading p, .symptom-navigator-scope, .symptom-navigator-empty, .symptom-navigator-status, .symptom-association-note { margin: 0; color: var(--ca-ink-2); font-size: .8125rem; line-height: 1.6; }
.symptom-navigator-scope { padding: 8px 10px; border-left: 2px solid var(--chat-link); color: var(--chat-muted); background: var(--chat-chrome); }
.symptom-navigator-empty { display: grid; gap: 7px; padding: 12px; border: 1px solid var(--chat-line); border-radius: var(--radius-card); }
.symptom-navigator-status { padding: 10px 2px; }
.symptom-navigator-urgent { padding: 13px 15px; border: 1px solid #9f5d57; border-radius: var(--radius-card); color: #ffe3df; background: #332127; }
.symptom-navigator-urgent strong { font-size: .875rem; }
.symptom-navigator-urgent p { margin: 5px 0 0; font-size: .8125rem; line-height: 1.65; }
.symptom-navigation-results { display: grid; gap: 9px; padding: 0; margin: 0; list-style: none; }
.symptom-navigation-card { display: grid; gap: 7px; padding: 13px 14px; border: 1px solid var(--chat-line); border-radius: var(--radius-card); background: var(--chat-chrome); }
.symptom-navigation-card-heading { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.navigator-kicker { color: var(--chat-muted); font-size: .65625rem; }
.symptom-navigation-card h3 { margin: 2px 0 0; color: var(--chat-ink); font-size: .9375rem; font-weight: 650; }
.matched-term { margin: 0; color: var(--chat-muted); font-size: .6875rem; }
.symptom-topic-summary { margin: 0; color: var(--ca-ink-2); font-size: .8125rem; line-height: 1.6; }
.graph-relations-label { margin: 2px 0 0; color: var(--chat-ink); font-size: .75rem; font-weight: 600; }
.symptom-graph-relations { display: grid; gap: 6px; padding: 0; margin: 0; list-style: none; }
.symptom-graph-relations li { display: grid; gap: 3px; padding: 8px 9px; border-radius: 7px; background: var(--chat-bg); }
.symptom-relation-line { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; font-size: .75rem; line-height: 1.5; }
.symptom-relation-line a, .navigator-link { color: var(--chat-link); text-decoration: none; }
.symptom-relation-line a:hover, .navigator-link:hover { text-decoration: underline; text-underline-offset: 3px; }
.symptom-relation-line span { color: var(--chat-muted); }
.symptom-graph-relations small { color: var(--chat-muted); font-size: .65625rem; line-height: 1.5; overflow-wrap: anywhere; }
.symptom-association-note { color: var(--chat-muted); font-size: .75rem; }
.message-symptom-links { display: grid; gap: 8px; margin-top: 12px; }
.symptom-inline-detail { padding: 9px 11px; border: 1px solid var(--chat-line); border-radius: 7px; background: var(--chat-chrome); font-size: .8125rem; }
.symptom-inline-detail summary { color: var(--chat-link); cursor: pointer; }
.symptom-inline-detail > :not(summary) { margin-top: 9px; }
.chat-message-list { display: grid; grid-template-columns: minmax(0, 1fr); align-content: start; gap: 27px; padding: 24px 0 28px; margin-block: 0; margin-inline: auto; list-style: none; }
.chat-message, .message-body { min-width: 0; }
.message-body { display: grid; gap: 8px; }
.message-user { justify-self: end; max-width: 84%; }
.message-user .message-body { width: fit-content; max-width: 100%; padding: 10px 14px; border-radius: var(--radius-card) var(--radius-card) 3px var(--radius-card); background: var(--ca-accent-surface); }
.message-assistant { justify-self: start; width: 100%; max-width: 100%; }
.message-assistant .message-body { padding: 0; }
.message-header { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 7px; min-height: 22px; }
.message-header strong { color: var(--chat-ink); font-size: .8125rem; font-weight: 650; }
.message-header svg { width: 17px; height: 17px; color: var(--chat-link); }
.answer-status { color: var(--chat-muted); font-size: .75rem; }
.message-content { margin: 0; color: var(--chat-ink); font-size: 1rem; line-height: 1.78; overflow-wrap: anywhere; white-space: pre-wrap; }
.message-user .message-content { font-size: .9375rem; line-height: 1.65; }
.message-safety-note { margin: 0; color: #e8d2ab; font-size: .8125rem; line-height: 1.6; }
.excerpt-answer { display: grid; gap: 8px; margin-top: 2px; }
.excerpt-answer h3 { margin: 0; color: var(--ca-ink-2); font-size: .75rem; font-weight: 600; }
.excerpt-answer blockquote { margin: 0; padding: 0 0 0 11px; color: var(--ca-ink-2); }
.excerpt-answer blockquote p { margin: 0 0 3px; font-size: .875rem; line-height: 1.65; white-space: pre-wrap; }
.excerpt-answer cite { color: var(--chat-muted); font-size: .6875rem; font-style: normal; }
.inline-references { display: inline; white-space: normal; margin-inline-start: .2em; }
.inline-references button { min-width: 26px; min-height: 26px; margin-inline: 1px; padding: 0 3px; border: none; border-radius: 5px; color: var(--chat-link); background: var(--chat-raised); font-size: .75rem; vertical-align: .08em; cursor: pointer; }
.inline-references button:hover { background: var(--ca-accent-surface); }
.message-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 3px 7px; margin-top: 2px; }
.message-actions .icon-button { width: 32px; min-height: 32px; }
.message-actions .icon-button svg { width: 16px; height: 16px; }
.detail-action { min-height: 32px; padding: 4px 6px; color: var(--chat-link); font-size: .75rem; text-decoration: none; }
.detail-action svg { width: 15px; height: 15px; }
.retry-message { justify-self: start; }
.scroll-latest { position: sticky; z-index: 1; bottom: 12px; display: flex; align-items: center; gap: 6px; min-height: 36px; margin: 0 auto 12px; padding: 5px 11px; border: 1px solid var(--chat-line); border-radius: var(--radius-panel); color: var(--ca-ink-2); background: var(--chat-chrome); box-shadow: 0 4px 18px rgb(0 0 0 / 18%); font-size: .75rem; cursor: pointer; }
.scroll-latest svg { width: 14px; height: 14px; }

.chat-compose-area { padding: 8px 0 max(16px, env(safe-area-inset-bottom)); background: var(--chat-bg); }
.chat-boundary-note, .chat-privacy-brief { margin: 0 0 3px; color: var(--chat-muted); font-size: .6875rem; line-height: 1.5; overflow-wrap: anywhere; }
.chat-boundary-note { color: var(--ca-ink-2); }
.chat-privacy-brief { margin-bottom: 8px; }
.composer-mode-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; min-height: 27px; }
.composer-mode-row span { color: var(--chat-muted); font-size: .6875rem; }
.composer-mode-row button { min-height: 28px; padding: 4px 7px; border: 0; border-radius: 5px; color: var(--chat-link); background: transparent; font-size: .6875rem; cursor: pointer; }
.composer-mode-row button:hover:not(:disabled) { background: var(--ca-surface-hover); }
.composer-mode-row button:disabled { opacity: .55; cursor: not-allowed; }
.chat-composer { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: end; gap: 8px; padding: 5px 6px 5px 13px; border: 1px solid var(--ca-line-strong); border-radius: var(--radius-panel); background: var(--chat-chrome); transition: border-color 120ms ease, box-shadow 120ms ease; }
.chat-composer:focus-within { border-color: var(--ca-focus); box-shadow: 0 0 0 2px rgb(118 217 235 / 13%); }
.chat-workspace .chat-composer textarea { display: block; width: 100%; min-height: 42px; max-height: min(24dvh, 12rem); padding: 8px 0; appearance: none; border: 0; border-radius: 0; outline: 0; box-shadow: none; color: var(--chat-ink); background: transparent; font: inherit; font-size: .9375rem; line-height: 1.55; overflow-y: auto; overflow-wrap: anywhere; resize: none; }
.chat-composer textarea::placeholder { color: var(--chat-muted); }
.chat-composer textarea:focus-visible { outline: none; }
.composer-actions { display: flex; align-items: center; gap: 5px; padding-bottom: 2px; }
.composer-count { color: var(--chat-muted); font-size: .6875rem; font-variant-numeric: tabular-nums; white-space: nowrap; }
.composer-send, .composer-stop { width: 38px; min-height: 38px; border-radius: var(--radius-control); }
.composer-send { color: #121820; background: var(--ca-accent); }
.icon-button.composer-send:hover:not(:disabled) { color: #121820; background: var(--ca-accent-hover); }
.composer-send:disabled, .composer-stop:disabled { color: var(--chat-muted); background: var(--chat-raised); cursor: not-allowed; }
.composer-stop { color: var(--chat-ink); background: var(--chat-raised); }
.composer-stop svg { width: 14px; height: 14px; fill: currentColor; }
.chat-privacy-details { margin-top: 5px; color: var(--chat-muted); font-size: .6875rem; line-height: 1.5; }
.chat-privacy-details summary { width: fit-content; min-height: 24px; padding-top: 2px; cursor: pointer; }
.chat-privacy-details p { margin: 0 0 2px; }
.chat-error-banner { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 0 0 9px; padding: 7px 9px; border-radius: 6px; color: #ffe1dc; background: #33212a; font-size: .8125rem; line-height: 1.5; overflow-wrap: anywhere; }
.chat-error-banner .icon-button { color: inherit; }
.retry-connect { min-height: 34px; flex: none; padding: 4px 9px; border: 1px solid currentColor; border-radius: 5px; color: inherit; background: transparent; cursor: pointer; }

.chat-workspace[data-panel-open="true"]:not([data-overlay-details="true"]) { grid-template-columns: var(--chat-sidebar-width) minmax(0, 1fr) var(--chat-detail-width); }
.chat-details { display: flex; grid-column: 3; min-width: 0; min-height: 0; flex-direction: column; overflow: hidden; padding: 0 17px 16px; border-left: 1px solid var(--chat-line); color: var(--ca-ink-2); background: var(--chat-chrome); font-size: .8125rem; }
.detail-header { justify-content: space-between; gap: 8px; min-height: 68px; padding-block: 10px; }
.detail-header > div { min-width: 0; }
.detail-header h2 { margin: 0 0 3px; color: var(--chat-ink); font-size: .9375rem; }
.detail-header p { margin: 0; overflow: hidden; color: var(--chat-muted); font-size: .6875rem; line-height: 1.4; text-overflow: ellipsis; white-space: nowrap; }
.detail-tabs { display: flex; flex: none; gap: 5px; padding-block: 4px 9px; }
.detail-tabs button { min-height: 32px; padding: 4px 9px; border: 0; border-radius: 5px; color: var(--chat-muted); background: transparent; font-size: .75rem; cursor: pointer; }
.detail-tabs button[aria-selected="true"] { color: var(--chat-ink); background: var(--ca-accent-surface); }
.detail-content { min-height: 0; overflow: auto; overscroll-behavior: contain; padding: 2px 1px 12px; }
.detail-note { margin: 0 0 10px; color: var(--chat-muted); font-size: .75rem; line-height: 1.55; overflow-wrap: anywhere; }
.reference-list, .graph-entities { margin: 0; padding: 0; list-style: none; }
.reference-list > li { padding: 11px 4px 13px; scroll-margin-block-start: 10px; overflow-wrap: anywhere; }
.reference-list > li + li { border-top: 1px solid var(--chat-line); }
.reference-list .reference-selected { border-radius: 6px; background: var(--chat-raised); }
.reference-list > li:focus { outline: 2px solid var(--ca-focus); outline-offset: -2px; }
.reference-list h3 { margin: 0; color: var(--chat-ink); font-size: .8125rem; }
.reference-list p { margin: 5px 0 7px; color: var(--ca-ink-2); font-size: .8125rem; line-height: 1.65; white-space: pre-wrap; }
.reference-number { color: var(--chat-link); font-size: .75rem; }
.chat-details a { color: var(--chat-link); text-underline-offset: 3px; }
.reference-list a { font-size: .75rem; }
.reference-badge { margin-left: 6px; padding: 1px 5px; border: 1px solid var(--ca-accent-line); border-radius: 999px; color: var(--ca-accent-soft); font-size: .625rem; font-weight: 600; vertical-align: 1px; white-space: nowrap; }
.reference-source { margin: 6px 0 0; color: var(--chat-muted); font-size: .6875rem; }
.reference-source a { font-size: .6875rem; }
.supporting-evidence { margin-top: 12px; }
.supporting-evidence > summary { min-height: 38px; padding-block: 8px; cursor: pointer; }
.graph-entities { display: grid; gap: 4px; margin-top: 6px; }
.graph-entities a { display: inline-flex; min-height: 36px; align-items: center; padding: 4px 6px; border-radius: 5px; overflow-wrap: anywhere; }
.graph-entities a:hover { background: var(--ca-surface-hover); }
.graph-version { margin-bottom: 8px; }
.chat-backdrop { position: absolute; z-index: 3; inset: 0; background: rgb(3 7 13 / 58%); }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }

.chat-workspace[data-panel-open="true"][data-overlay-details="true"] .chat-details { position: absolute; z-index: 4; grid-column: auto; top: 0; right: 0; bottom: 0; left: auto; width: min(400px, 92%); border-left: 1px solid var(--chat-line); }
.chat-workspace[data-panel-open="true"][data-overlay-details="true"] { grid-template-columns: var(--chat-sidebar-width) minmax(0, 1fr); }
.chat-workspace[data-sidebar="collapsed"][data-panel-open="true"][data-overlay-details="true"] { grid-template-columns: 0 minmax(0, 1fr); }

@media (max-width: 760px) {
  .chat-workspace { --chat-sidebar-width: 0px; --chat-gutter: 16px; grid-template-columns: minmax(0, 1fr); }
  .chat-main { grid-column: 1; padding-top: 0; }
  .chat-sidebar { position: absolute; z-index: 4; inset: 0 auto 0 0; width: min(292px, 88vw); padding: 18px 12px; visibility: hidden; transform: translateX(-102%); transition: transform 180ms ease, visibility 180ms; }
  .chat-sidebar.sidebar-open { visibility: visible; transform: translateX(0); }
  .chat-sidebar-heading { margin-top: 2px; }
  .mobile-close { display: inline-flex; }
  .sidebar-toggle { width: 40px; min-height: 40px; margin-inline-start: -4px; }
  .chat-topbar { min-height: 50px; }
  .chat-empty-state { padding-block: 20px; }
  .symptom-navigator { padding-block: 18px 22px; }
  .symptom-navigation-card { padding: 11px; }
  .chat-empty-state h2 { font-size: 1.1875rem; }
  .chat-suggestions { display: grid; grid-template-columns: 1fr; gap: 1px; width: 100%; }
  .chat-suggestions button { width: 100%; min-height: 40px; justify-content: space-between; }
  .chat-message-list { gap: 22px; padding-block: 20px 24px; }
  .chat-message, .message-assistant { max-width: 100%; }
  .message-user { max-width: 86%; }
  .message-content { font-size: .9375rem; line-height: 1.72; }
  .chat-compose-area { padding-block: 6px max(8px, env(safe-area-inset-bottom)); }
  .chat-boundary-note, .chat-privacy-brief, .chat-privacy-details { font-size: .6875rem; }
  .chat-workspace .chat-composer textarea { min-height: 44px; font-size: 1rem; }
  .composer-send, .composer-stop { width: 44px; min-height: 44px; }
  .knowledge-trigger { min-height: 40px; }
  .chat-workspace[data-panel-open="true"][data-overlay-details="true"] { grid-template-columns: minmax(0, 1fr); }
  .chat-workspace[data-panel-open="true"][data-overlay-details="true"] .chat-main { grid-column: 1; }
  .chat-workspace[data-panel-open="true"][data-overlay-details="true"] .chat-details { position: absolute; z-index: 4; grid-column: auto; top: 0; right: 0; bottom: 0; left: auto; width: min(400px, 100%); border-left: 0; }
  .conversation-actions { opacity: 1; }
}
@media (max-width: 420px) {
  .knowledge-trigger { gap: 5px; padding-inline: 6px; font-size: .6875rem; }
  .chat-session-title { font-size: .6875rem; }
  .chat-topbar { gap: 4px; }
  .chat-boundary-note { max-width: 100%; }
}
@media (pointer: coarse) {
  .conversation-actions { opacity: 1; }
  .conversation-actions .icon-button { width: 36px; min-height: 40px; }
  .detail-tabs button, .knowledge-trigger, .detail-action { min-height: 40px; }
}
@media (prefers-reduced-motion: reduce) {
  .chat-workspace *, .chat-workspace *::before, .chat-workspace *::after { scroll-behavior: auto !important; transition-duration: .01ms !important; }
}
</style>

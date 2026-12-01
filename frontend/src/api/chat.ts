import type { Envelope, ExplainResult, RetrievalEvidence } from './graph'

export type ChatRole = 'user' | 'assistant'
export type ChatMessageStatus = 'completed' | 'pending' | 'cancelled' | 'failed'

export interface ChatMessage {
  id: string
  role: ChatRole
  content: string
  status: ChatMessageStatus
  intent?: string
  createdAt: string
  revision: number
  snapshot?: ExplainResult
}

export interface ChatSession {
  id: string
  title: string
  createdAt: string
  updatedAt: string
  version: number
  persist: boolean
  messages: ChatMessage[]
}

export interface ChatAcceptedEvent {
  requestId?: string
  messageId?: string
  version?: number
  seq?: number
}

export interface ChatStreamCallbacks {
  onAccepted?: (event: ChatAcceptedEvent) => void
  onStage?: (stage: string) => void
  onDelta?: (text: string) => void
  onReset?: () => void
  onEvidence?: (snapshot: ExplainResult) => void
  onDone?: (message?: ChatMessage) => void
}

const CLIENT_KEY = 'cardioatlas.chat.client.v1'
let volatileClientId = ''

export function getChatClientId(): string {
  try {
    const existing = window.localStorage.getItem(CLIENT_KEY)
    if (existing) return existing
    const value = window.sessionStorage.getItem(CLIENT_KEY) || crypto.randomUUID()
    window.localStorage.setItem(CLIENT_KEY, value)
    return value
  } catch {
    if (!volatileClientId) volatileClientId = crypto.randomUUID()
    return volatileClientId
  }
}

function headers(json = false): HeadersInit {
  return {
    ...(json ? { 'Content-Type': 'application/json' } : {}),
    'X-Chat-Client': getChatClientId(),
  }
}

async function responseBody<T>(response: Response): Promise<Envelope<T>> {
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(body?.error?.message || '对话服务暂不可用')
  }
  return body as Envelope<T>
}

export async function createChatSession(signal?: AbortSignal): Promise<ChatSession> {
  const response = await fetch('/api/v1/chat/sessions', {
    method: 'POST',
    headers: headers(true),
    body: JSON.stringify({}),
    signal,
  })
  const result = await responseBody<ChatSession | { session: ChatSession }>(response)
  return normalizeSession(result.data)
}

export async function listChatSessions(signal?: AbortSignal): Promise<ChatSession[]> {
  const response = await fetch('/api/v1/chat/sessions', { headers: headers(), signal })
  const result = await responseBody<ChatSession[] | { sessions?: ChatSession[]; items?: ChatSession[] }>(response)
  const data = result.data
  if (Array.isArray(data)) return data.map(normalizeSession)
  return (data.sessions ?? data.items ?? []).map(normalizeSession)
}

export async function getChatSession(id: string, signal?: AbortSignal): Promise<ChatSession> {
  const response = await fetch(`/api/v1/chat/sessions/${encodeURIComponent(id)}`, { headers: headers(), signal })
  const result = await responseBody<ChatSession | { session: ChatSession }>(response)
  return normalizeSession(result.data)
}

export async function renameChatSession(id: string, title: string, signal?: AbortSignal): Promise<ChatSession> {
  const response = await fetch(`/api/v1/chat/sessions/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    headers: headers(true),
    body: JSON.stringify({ title }),
    signal,
  })
  const result = await responseBody<ChatSession | { session: ChatSession }>(response)
  return normalizeSession(result.data)
}

export async function deleteChatSession(id: string, signal?: AbortSignal): Promise<void> {
  const response = await fetch(`/api/v1/chat/sessions/${encodeURIComponent(id)}`, {
    method: 'DELETE',
    headers: headers(),
    signal,
  })
  await responseBody<unknown>(response)
}

export async function cancelChatTurn(sessionId: string, requestId: string): Promise<void> {
  const timeoutController = new AbortController()
  const timeout = window.setTimeout(() => timeoutController.abort(), 3000)
  try {
    const response = await fetch(`/api/v1/chat/sessions/${encodeURIComponent(sessionId)}/cancel`, {
      method: 'POST',
      headers: headers(true),
      body: JSON.stringify({ requestId }),
      signal: timeoutController.signal,
    })
    await responseBody<unknown>(response)
  } finally {
    window.clearTimeout(timeout)
  }
}

function normalizeSession(data: ChatSession | { session: ChatSession }): ChatSession {
  const session = 'session' in data ? data.session : data
  return { ...session, messages: session.messages ?? [] }
}

function parseEventBlock(block: string): { event: string; data: unknown } | null {
  let event = 'message'
  const dataLines: string[] = []
  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
  }
  if (!dataLines.length) return null
  const raw = dataLines.join('\n')
  if (raw === '[DONE]') return { event: 'done', data: {} }
  try {
    return { event, data: JSON.parse(raw) }
  } catch {
    return { event, data: { text: raw, message: raw } }
  }
}

function dispatchSseEvent(
  parsed: { event: string; data: unknown },
  callbacks: ChatStreamCallbacks,
) {
  const data = (parsed.data && typeof parsed.data === 'object' ? parsed.data : {}) as Record<string, unknown>
  if (parsed.event === 'accepted') {
    callbacks.onAccepted?.(data as ChatAcceptedEvent)
  } else if (parsed.event === 'stage') {
    callbacks.onStage?.(String(data.stage ?? 'processing'))
  } else if (parsed.event === 'delta') {
    callbacks.onDelta?.(String(data.text ?? ''))
  } else if (parsed.event === 'reset') {
    callbacks.onReset?.()
  } else if (parsed.event === 'evidence') {
    const snapshot = (data.snapshot ?? data.result ?? data) as ExplainResult
    callbacks.onEvidence?.(snapshot)
  } else if (parsed.event === 'done') {
    const message = data.message as ChatMessage | undefined
    callbacks.onDone?.(message)
  } else if (parsed.event === 'error') {
    const reason = String(data.message ?? data.error ?? '回答生成失败，请稍后重试。')
    throw new Error(reason)
  }
}

export async function streamChatMessage(
  sessionId: string,
  payload: { clientMessageId: string; content: string; expectedVersion: number; webMode: boolean },
  callbacks: ChatStreamCallbacks,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`/api/v1/chat/sessions/${encodeURIComponent(sessionId)}/messages`, {
    method: 'POST',
    headers: { ...headers(true), Accept: 'text/event-stream' },
    body: JSON.stringify(payload),
    signal,
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body?.error?.message || '消息发送失败')
  }
  if (!response.body) throw new Error('当前浏览器无法读取流式回答')

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let completed = false
  let lastSequence = 0

  function dispatchBlock(block: string) {
    const parsed = parseEventBlock(block)
    if (!parsed) return
    const data = parsed.data && typeof parsed.data === 'object' ? parsed.data as Record<string, unknown> : {}
    const sequence = Number(data.seq)
    if (Number.isSafeInteger(sequence) && sequence > 0) {
      if (sequence <= lastSequence) return
      lastSequence = sequence
    }
    dispatchSseEvent(parsed, callbacks)
    if (parsed.event === 'done') completed = true
  }

  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer = (buffer + decoder.decode(value, { stream: true })).replace(/\r\n/g, '\n')
      let boundary = buffer.indexOf('\n\n')
      while (boundary >= 0) {
        const block = buffer.slice(0, boundary)
        buffer = buffer.slice(boundary + 2)
        dispatchBlock(block)
        boundary = buffer.indexOf('\n\n')
      }
    }
    buffer += decoder.decode()
    dispatchBlock(buffer)
    if (!completed) throw new Error('回答连接已中断，可以重试这一轮。')
  } catch (error) {
    await reader.cancel().catch(() => undefined)
    throw error
  }
}

export function evidenceCount(snapshot?: ExplainResult): number {
  return snapshot?.evidence?.length ?? snapshot?.citations?.length ?? 0
}

export function messageEvidence(message?: ChatMessage): RetrievalEvidence[] {
  return message?.snapshot?.evidence ?? []
}

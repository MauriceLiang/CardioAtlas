export interface ChatSessionStamp {
  id: string
  updatedAt: string
}

export interface ChatSessionGroup<T extends ChatSessionStamp> {
  id: 'today' | 'yesterday' | 'week' | 'older'
  label: string
  sessions: T[]
}

export function groupChatSessions<T extends ChatSessionStamp>(sessions: readonly T[], now?: Date): ChatSessionGroup<T>[]

export interface KnowledgeSelectionStamp {
  sessionId: string
  messageId: string
  tab: 'sources' | 'graph' | 'visual'
  citationNumber?: number
}

export function selectionForSession<T extends KnowledgeSelectionStamp>(selection: T | null | undefined, sessionId: string): T | null

export interface ChatTurnStamp {
  sessionId: string
  clientMessageId: string
  epoch: number
}

export function isCurrentTurn<T extends ChatTurnStamp>(active: T | null | undefined, candidate: ChatTurnStamp | null | undefined): boolean

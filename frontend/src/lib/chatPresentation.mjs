const DAY_MS = 24 * 60 * 60 * 1000

function localDayNumber(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return Number.NaN
  return Math.floor(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / DAY_MS)
}

export function groupChatSessions(sessions, now = new Date()) {
  const today = localDayNumber(now)
  const groups = [
    { id: 'today', label: '今天', sessions: [] },
    { id: 'yesterday', label: '昨天', sessions: [] },
    { id: 'week', label: '近 7 天', sessions: [] },
    { id: 'older', label: '更早', sessions: [] },
  ]

  for (const session of [...sessions].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))) {
    const day = localDayNumber(session.updatedAt)
    const age = Number.isNaN(day) ? 8 : Math.max(0, today - day)
    const group = age === 0 ? groups[0] : age === 1 ? groups[1] : age <= 7 ? groups[2] : groups[3]
    group.sessions.push(session)
  }

  return groups.filter((group) => group.sessions.length)
}

export function selectionForSession(selection, sessionId) {
  return selection?.sessionId === sessionId ? selection : null
}

export function isCurrentTurn(active, candidate) {
  return Boolean(active && candidate
    && active.sessionId === candidate.sessionId
    && active.clientMessageId === candidate.clientMessageId
    && active.epoch === candidate.epoch)
}

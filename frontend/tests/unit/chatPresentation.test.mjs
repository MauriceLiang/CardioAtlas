import assert from 'node:assert/strict'
import test from 'node:test'
import { groupChatSessions, isCurrentTurn, selectionForSession } from '../../src/lib/chatPresentation.mjs'

const now = new Date('2026-12-01T12:00:00+08:00')

test('sessions are grouped by their local update day and empty groups are omitted', () => {
  const sessions = [
    { id: 'old', updatedAt: '2026-11-20T12:00:00+08:00' },
    { id: 'today-a', updatedAt: '2026-12-01T09:00:00+08:00' },
    { id: 'yesterday', updatedAt: '2026-11-30T19:00:00+08:00' },
    { id: 'today-b', updatedAt: '2026-12-01T10:00:00+08:00' },
    { id: 'week', updatedAt: '2026-11-26T12:00:00+08:00' },
  ]

  assert.deepEqual(groupChatSessions(sessions, now).map(({ id, sessions: items }) => [id, items.map(({ id: itemId }) => itemId)]), [
    ['today', ['today-b', 'today-a']],
    ['yesterday', ['yesterday']],
    ['week', ['week']],
    ['older', ['old']],
  ])
  assert.equal(sessions[0].id, 'old', 'grouping must not mutate the server list')
})

test('evidence selection is scoped to the active conversation', () => {
  const selection = { sessionId: 'session-a', messageId: 'answer-1', tab: 'sources' }
  assert.equal(selectionForSession(selection, 'session-a'), selection)
  assert.equal(selectionForSession(selection, 'session-b'), null)
  assert.equal(selectionForSession(null, 'session-a'), null)
})

test('stream callbacks only mutate the exact active turn', () => {
  const active = { sessionId: 'session-a', clientMessageId: 'message-a', epoch: 3 }
  assert.equal(isCurrentTurn(active, active), true)
  assert.equal(isCurrentTurn(active, { ...active, sessionId: 'session-b' }), false)
  assert.equal(isCurrentTurn(active, { ...active, epoch: 2 }), false)
  assert.equal(isCurrentTurn(active, { ...active, clientMessageId: 'message-b' }), false)
  assert.equal(isCurrentTurn(null, active), false)
})

import assert from 'node:assert/strict'
import test from 'node:test'
import { isUrgentSymptomDescription, matchSymptomTopics } from '../../src/lib/symptomTopicMatcher.mjs'

const topics = [
  { id: 'symptom.chest_discomfort', kind: 'symptom', zhName: '胸部不适', aliases: ['胸痛'], sourceIds: ['source.course'] },
  { id: 'symptom.shortness_of_breath', kind: 'symptom', zhName: '气促', aliases: ['呼吸困难'], sourceIds: ['source.course'] },
  { id: 'symptom.neck_pain', kind: 'symptom', zhName: '颈部疼痛或不适', aliases: ['颈部不适'], sourceIds: ['source.course'] },
  { id: 'condition.coronary_disease', kind: 'condition', zhName: '冠心病', aliases: [], sourceIds: ['source.course'] },
]

test('matches only allowlisted symptom terms and preserves their mention order', () => {
  const matches = matchSymptomTopics('最近有胸痛，也想了解呼吸困难', topics)
  assert.deepEqual(matches.map(({ topic }) => topic.id), ['symptom.chest_discomfort', 'symptom.shortness_of_breath'])
  assert.equal(matches[0].matchedTerm, '胸痛')
})

test('does not match a negated symptom or non-symptom entities', () => {
  const matches = matchSymptomTopics('我没有胸痛，但有呼吸困难；顺便问冠心病', topics)
  assert.deepEqual(matches.map(({ topic }) => topic.id), ['symptom.shortness_of_breath'])
  assert.deepEqual(matchSymptomTopics('最近头痛', topics), [])
})

test('urgent current descriptions are handled locally and negated/history descriptions are not', () => {
  assert.equal(isUrgentSymptomDescription('我现在胸痛并且呼吸困难'), true)
  assert.equal(isUrgentSymptomDescription('家人刚晕倒，叫不醒'), true)
  assert.equal(isUrgentSymptomDescription('现在呼吸困难'), true)
  assert.equal(isUrgentSymptomDescription('胸痛的课程主题'), false)
  assert.equal(isUrgentSymptomDescription('我没有胸痛但现在呼吸困难'), true)
  assert.equal(isUrgentSymptomDescription('呼吸困难是什么'), false)
  assert.equal(isUrgentSymptomDescription('我没有胸痛，想了解胸部不适'), false)
  assert.equal(isUrgentSymptomDescription('以前有过胸痛，已经缓解'), false)
  assert.equal(isUrgentSymptomDescription('以前胸痛和呼吸困难，已经好了'), false)
  assert.equal(isUrgentSymptomDescription('现在胸痛并且没有缓解'), true)
})

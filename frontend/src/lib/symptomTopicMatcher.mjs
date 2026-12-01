const NEGATION_BEFORE = /(?:没有|无|否认|未见|未有|并无|不伴|不再|不存在)(?:.{0,7})$/u
const HISTORICAL_CONTEXT = /(?:以前|过去|曾经|既往|历史上|已经缓解|早就好了)/u
const ACTIVE_CONTEXT = /(?:现在|目前|此刻|正在|突然|刚(?:刚|才)?|今天|最近|持续|加重|又出现|怎么办|急救|叫救护车)/u
const EDUCATIONAL_CONTEXT = /(?:什么|如何|怎么|知识|学习|教材|课程|主题|定义|通常|一般|原因|关联|有什么关系|区别)/u
const RESOLVED_CONTEXT = /(?:现在|目前).{0,8}(?:已经缓解|已经好了|不再痛|不痛了|症状消失|没事了)|(?:已缓解|已经好了|不痛了|不再.{0,4}痛)/u
const ONGOING_CONTEXT = /(?:还在|持续|反复|越来越|加重|恶化|现在.{0,10}(?:又|仍|还).{0,10}(?:胸痛|胸闷|喘|呼吸困难|冷汗))/u
const RED_FLAG = /(?:胸痛|胸闷|胸部压迫|胸口压迫|呼吸困难|喘不上气|严重气促|晕厥|昏厥|晕倒|昏倒|叫不醒|意识不清|无法呼吸|不能呼吸)/u

function isNegated(text, index) {
  const before = text.slice(Math.max(0, index - 14), index)
  const lastContrast = Math.max(...['但', '但是', '不过', '可是', '而'].map((word) => before.lastIndexOf(word)))
  return NEGATION_BEFORE.test(before.slice(lastContrast + 1))
}

export function matchSymptomTopics(query, topics) {
  const text = String(query ?? '').normalize('NFC').toLocaleLowerCase()
  if (!text.trim() || !Array.isArray(topics)) return []

  const matches = []
  for (const topic of topics) {
    if (!topic || topic.kind !== 'symptom' || !topic.id) continue
    const terms = [...new Set([topic.zhName, ...(Array.isArray(topic.aliases) ? topic.aliases : [])]
      .filter((term) => typeof term === 'string' && term.trim()))]
      .sort((a, b) => b.length - a.length)
    let firstMatch
    for (const term of terms) {
      const normalizedTerm = term.normalize('NFC').toLocaleLowerCase()
      let from = 0
      while (from < text.length) {
        const index = text.indexOf(normalizedTerm, from)
        if (index < 0) break
        if (!isNegated(text, index)) {
          firstMatch = { index, term }
          break
        }
        from = index + normalizedTerm.length
      }
      if (firstMatch) break
    }
    if (firstMatch) matches.push({ topic, matchedTerm: firstMatch.term, index: firstMatch.index })
  }
  return matches.sort((a, b) => a.index - b.index).slice(0, 5)
}

export function isUrgentSymptomDescription(query) {
  const text = String(query ?? '').normalize('NFC')
  if (EDUCATIONAL_CONTEXT.test(text)) return false
  const matches = [...text.matchAll(new RegExp(RED_FLAG.source, 'gu'))]
    .filter((match) => match.index !== undefined && !isNegated(text, match.index))
  if (!matches.length) return false
  const hasCurrentContext = ACTIVE_CONTEXT.test(text)
  if (RESOLVED_CONTEXT.test(text) && !ONGOING_CONTEXT.test(text)) return false
  if (HISTORICAL_CONTEXT.test(text) && !hasCurrentContext) return false
  if (matches.length > 1) return true
  if (/(?:叫不醒|意识不清|无法呼吸|不能呼吸)/u.test(matches[0][0])) return true
  const hasPersonalContext = /(?:我|本人|家人|他|她|身边的人|有人|妈妈|爸爸|父母|孩子|朋友)/u.test(text)
  return hasCurrentContext || hasPersonalContext
}

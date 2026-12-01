import type { Entity } from '../api/graph'

export interface SymptomTopicMatch {
  topic: Entity
  matchedTerm: string
  index: number
}

export function matchSymptomTopics(query: string, topics: readonly Entity[]): SymptomTopicMatch[]
export function isUrgentSymptomDescription(query: string): boolean

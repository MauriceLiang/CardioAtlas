import { nextTick, ref } from 'vue'

export type FlightRect = { x: number; y: number; width: number; height: number }
export type ExploreFlightDirection = 'home-to-explore' | 'explore-to-home'
export type ExploreFlightState = {
  id: number
  frame: string
  rect: FlightRect
  radius: string
  direction?: ExploreFlightDirection
  replacementFrame?: string
}

export const exploreFlight = ref<ExploreFlightState | null>(null)
export const exploreTarget = ref<FlightRect | null>(null)
export const exploreCanvasSettled = ref(false)
export const exploreFlightLanded = ref(false)
let resolveFrameMorph: (() => void) | null = null
let nextFlightId = 0

export function startExploreFlight(state: Omit<ExploreFlightState, 'id'>) {
  if (exploreFlight.value) finishExploreFlight()
  exploreTarget.value = null
  exploreCanvasSettled.value = false
  exploreFlightLanded.value = false
  exploreFlight.value = { ...state, id: ++nextFlightId }
}

export function morphExploreFlightFrame(frame: string) {
  const state = exploreFlight.value
  if (!state) {
    if (frame.startsWith('blob:')) void nextTick(() => URL.revokeObjectURL(frame))
    return Promise.resolve()
  }
  return new Promise<void>((resolve) => {
    resolveFrameMorph = resolve
    exploreFlight.value = { ...state, replacementFrame: frame }
  })
}

export function completeExploreFlightMorph() {
  const state = exploreFlight.value
  const replacementFrame = state?.replacementFrame
  if (!state || !replacementFrame) return

  exploreFlight.value = { ...state, frame: replacementFrame, replacementFrame: undefined }
  const resolve = resolveFrameMorph
  resolveFrameMorph = null
  resolve?.()

  if (state.frame.startsWith('blob:')) {
    void nextTick(() => URL.revokeObjectURL(state.frame))
  }
}

export function skipExploreFlightMorph() {
  const state = exploreFlight.value
  const replacementFrame = state?.replacementFrame
  if (!state || !replacementFrame) return

  exploreFlight.value = { ...state, replacementFrame: undefined }
  const resolve = resolveFrameMorph
  resolveFrameMorph = null
  resolve?.()

  if (replacementFrame.startsWith('blob:')) {
    void nextTick(() => URL.revokeObjectURL(replacementFrame))
  }
}

export function setExploreTarget(rect: FlightRect) {
  if (exploreFlight.value) exploreTarget.value = rect
}

export function markExploreCanvasSettled() {
  if (exploreFlight.value) exploreCanvasSettled.value = true
}

export function markExploreFlightLanded() {
  if (exploreFlight.value) exploreFlightLanded.value = true
}

export function finishExploreFlight() {
  const frames = new Set([exploreFlight.value?.frame, exploreFlight.value?.replacementFrame])
  exploreFlight.value = null
  exploreTarget.value = null
  exploreCanvasSettled.value = false
  exploreFlightLanded.value = false
  const resolve = resolveFrameMorph
  resolveFrameMorph = null
  resolve?.()
  for (const frame of frames) {
    if (frame?.startsWith('blob:')) {
      void nextTick(() => URL.revokeObjectURL(frame))
    }
  }
}

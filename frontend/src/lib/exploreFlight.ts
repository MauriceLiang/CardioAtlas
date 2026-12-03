import { ref } from 'vue'

export type FlightRect = { x: number; y: number; width: number; height: number }
export type ExploreFlightState = { frame: string; rect: FlightRect; radius: string }

export const exploreFlight = ref<ExploreFlightState | null>(null)
export const exploreTarget = ref<FlightRect | null>(null)
export const exploreCanvasSettled = ref(false)
export const exploreFlightLanded = ref(false)

export function startExploreFlight(state: ExploreFlightState) {
  exploreTarget.value = null
  exploreCanvasSettled.value = false
  exploreFlightLanded.value = false
  exploreFlight.value = state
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
  exploreFlight.value = null
  exploreTarget.value = null
  exploreCanvasSettled.value = false
  exploreFlightLanded.value = false
}

export interface QueryGate {
  begin: () => number
  isCurrent: (generation: number) => boolean
  invalidate: () => void
}

export function createQueryGate(): QueryGate {
  let current = 0
  return {
    begin() {
      current += 1
      return current
    },
    isCurrent(generation: number) {
      return generation === current
    },
    invalidate() {
      current += 1
    },
  }
}

export type BubblePhase = 'spawn' | 'tick'
export type BubbleSpeaker = 'worker' | 'teeny'

export interface BubbleThreshold {
  x: number
  y: number
}

export interface BubblePoint {
  x: number
  y: number
}

export interface BubbleSlotSnapshot {
  occupied: boolean
  left: number
}

export const BUBBLE_HEAD_OFFSET = 2.3
export const BUBBLE_MAX_SECONDS = 12
export const BUBBLE_BASE_SECONDS = 2.6
export const BUBBLE_SECONDS_PER_CHAR = 0.07

const normZero = (n: number): number => (n === 0 ? 0 : n)

export const BUBBLE_CROWD_THRESHOLDS: Readonly<Record<BubblePhase, Readonly<BubbleThreshold>>> = (() => {
  const map = Object.create(null) as Record<BubblePhase, Readonly<BubbleThreshold>>
  map.spawn = Object.freeze({ x: 190, y: 74 })
  map.tick = Object.freeze({ x: 150, y: 54 })
  return Object.freeze(map)
})()

export function lookupBubbleThreshold(phase: string): Readonly<BubbleThreshold> | null {
  if (typeof phase !== 'string' || !Object.hasOwn(BUBBLE_CROWD_THRESHOLDS, phase)) return null
  return BUBBLE_CROWD_THRESHOLDS[phase as BubblePhase]
}

export function computeBubbleDurationSeconds(text: string): number {
  if (typeof text !== 'string') return 0
  const clean = text.trim()
  if (!clean) return 0
  return Math.min(BUBBLE_MAX_SECONDS, BUBBLE_BASE_SECONDS + clean.length * BUBBLE_SECONDS_PER_CHAR)
}

export function projectNdcToBubbleViewport(
  ndcX: number,
  ndcY: number,
  ndcZ: number,
  width: number,
  height: number,
): BubblePoint | null {
  if (
    !Number.isFinite(ndcX)
    || !Number.isFinite(ndcY)
    || !Number.isFinite(ndcZ)
    || !Number.isFinite(width)
    || !Number.isFinite(height)
    || width <= 0
    || height <= 0
  ) {
    return null
  }
  if (Math.abs(ndcZ) > 1 || Math.abs(ndcX) > 0.9 || ndcY > 0.8 || ndcY < -0.7) {
    return null
  }
  return {
    x: normZero((ndcX * 0.5 + 0.5) * width),
    y: normZero((0.5 - ndcY * 0.5) * height),
  }
}

export function isBubbleCrowded(
  candidate: BubblePoint,
  others: readonly BubblePoint[],
  phase: BubblePhase,
): boolean {
  const threshold = lookupBubbleThreshold(phase)
  if (!threshold || !Number.isFinite(candidate.x) || !Number.isFinite(candidate.y)) return true
  return others.some(
    (other) =>
      Number.isFinite(other.x)
      && Number.isFinite(other.y)
      && Math.abs(other.x - candidate.x) < threshold.x
      && Math.abs(other.y - candidate.y) < threshold.y,
  )
}

export function selectBubbleSlotIndex(
  slots: readonly BubbleSlotSnapshot[],
  who: BubbleSpeaker,
): number {
  if (!Array.isArray(slots) || slots.length === 0) return -1
  const freeIndex = slots.findIndex((s) => !s.occupied)
  if (freeIndex >= 0) return freeIndex
  if (who !== 'teeny') return -1
  let bestIdx = 0
  for (let i = 1; i < slots.length; i++) {
    if (slots[i].left < slots[bestIdx].left) {
      bestIdx = i
    }
  }
  return bestIdx
}

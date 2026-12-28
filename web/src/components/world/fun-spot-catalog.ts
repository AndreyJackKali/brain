import {
  BALL_RADIUS,
  BALL_START,
  COUNTER,
  JAM_POST,
  PICKUP,
  PITCH,
  RUN_START,
  SEAT,
} from './activities'
import { platformAt, type PlatformId } from './layout'

export type StaticFunSpotId = 'swap-counter' | 'fire-seat' | 'jam-post' | 'run-start' | 'ship-pickup'

export interface StaticFunSpot {
  id: StaticFunSpotId
  x: number
  z: number
  reach: number
  prompt: string
  platform: PlatformId | null
}

export interface CandidateSpot {
  x: number
  z: number
  reach: number
  prompt: string
}

const RAW_SPOTS: readonly Omit<StaticFunSpot, 'platform'>[] = [
  { id: 'swap-counter', x: COUNTER[0], z: COUNTER[1], reach: 1.9, prompt: 'look at the hats' },
  { id: 'fire-seat', x: SEAT[0], z: SEAT[1], reach: 1.6, prompt: 'sit by the fire' },
  { id: 'jam-post', x: JAM_POST[0], z: JAM_POST[1], reach: 1.5, prompt: 'start the tune' },
  { id: 'run-start', x: RUN_START[0], z: RUN_START[1], reach: 1.8, prompt: 'start the run' },
  { id: 'ship-pickup', x: PICKUP[0], z: PICKUP[1], reach: 1.9, prompt: 'take a box' },
]

export const STATIC_FUN_SPOT_BY_ID: Readonly<Record<StaticFunSpotId, StaticFunSpot>> = (() => {
  const map = Object.create(null) as Record<StaticFunSpotId, StaticFunSpot>
  for (const s of RAW_SPOTS) {
    map[s.id] = Object.freeze({
      ...s,
      platform: platformAt(s.x, s.z)?.id ?? null,
    })
  }
  return Object.freeze(map)
})()

export function lookupStaticFunSpot(id: string): StaticFunSpot | null {
  if (typeof id !== 'string' || !Object.hasOwn(STATIC_FUN_SPOT_BY_ID, id)) return null
  return STATIC_FUN_SPOT_BY_ID[id as StaticFunSpotId]
}

export function findNearestReachableSpot<T extends CandidateSpot>(
  px: number,
  pz: number,
  spots: readonly T[],
): { spot: T; distance: number } | null {
  if (!Number.isFinite(px) || !Number.isFinite(pz) || !Array.isArray(spots)) return null
  let bestSpot: T | null = null
  let bestDistance = Infinity
  for (const s of spots) {
    if (!Number.isFinite(s.x) || !Number.isFinite(s.z) || !Number.isFinite(s.reach) || s.reach <= 0) continue
    const dist = Math.hypot(s.x - px, s.z - pz)
    if (dist <= s.reach && dist < bestDistance) {
      bestSpot = s
      bestDistance = dist
    }
  }
  return bestSpot ? { spot: bestSpot, distance: bestDistance } : null
}

export function deliveryRewardSparks(elapsedSeconds: number): number {
  if (!Number.isFinite(elapsedSeconds) || elapsedSeconds < 0) return 0
  return elapsedSeconds < 25 ? 8 : 5
}

export function deliveriesRemainingForTodo(deliveredCount: number): number {
  if (!Number.isFinite(deliveredCount) || deliveredCount <= 0) return 3
  return Math.max(0, 3 - Math.floor(deliveredCount))
}

export function describePitchGeometry() {
  return Object.freeze({
    width: PITCH.x1 - PITCH.x0,
    depth: PITCH.z1 - PITCH.z0,
    playableGoalHalfWidth: PITCH.half - BALL_RADIUS,
    playableGoalSpan: 2 * (PITCH.half - BALL_RADIUS),
    kickoffToGoalLine: PITCH.line - BALL_START[0],
  })
}

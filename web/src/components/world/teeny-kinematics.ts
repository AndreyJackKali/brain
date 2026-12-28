import { byId } from './layout'
import { HELLO, POLITE } from './teeny'

export type TeenyPaceMode = 'stroll' | 'hurry' | 'sprint'

export const TEENY_STROLL_SPEED = 3.9
export const TEENY_HURRY_SPEED = 6.6
export const TEENY_SPRINT_SPEED = TEENY_HURRY_SPEED * 1.45
export const TEENY_HURRY_DISTANCE_THRESHOLD = 30
export const TEENY_FOLLOW_STOP_GAP = 1.9
export const TEENY_FOLLOW_PATHFIND_GAP = 7

export const TEENY_PACE_BY_MODE: Readonly<Record<TeenyPaceMode, number>> = (() => {
  const map = Object.create(null) as Record<TeenyPaceMode, number>
  map.stroll = TEENY_STROLL_SPEED
  map.hurry = TEENY_HURRY_SPEED
  map.sprint = TEENY_SPRINT_SPEED
  return Object.freeze(map)
})()

export function lookupTeenyPace(mode: string): number | null {
  if (typeof mode !== 'string' || !Object.hasOwn(TEENY_PACE_BY_MODE, mode)) return null
  return TEENY_PACE_BY_MODE[mode as TeenyPaceMode]
}

export function stepShortestYaw(fromYaw: number, toYaw: number, maxStep: number): number {
  const base = Number.isFinite(fromYaw) ? fromYaw : 0
  if (!Number.isFinite(toYaw) || !Number.isFinite(maxStep) || maxStep <= 0) return base
  const delta = Math.atan2(Math.sin(toYaw - base), Math.cos(toYaw - base))
  return base + Math.max(-maxStep, Math.min(maxStep, delta))
}

export function selectShiftWalkPace(routeDistance: number): number {
  if (!Number.isFinite(routeDistance) || routeDistance <= TEENY_HURRY_DISTANCE_THRESHOLD) {
    return TEENY_STROLL_SPEED
  }
  return TEENY_HURRY_SPEED
}

export function computeFollowTargetSpeed(gap: number): {
  mode: 'idle' | 'trail' | 'pathfind'
  speed: number
} {
  if (!Number.isFinite(gap) || gap <= TEENY_FOLLOW_STOP_GAP) {
    return { mode: 'idle', speed: 0 }
  }
  if (gap > TEENY_FOLLOW_PATHFIND_GAP) {
    return { mode: 'pathfind', speed: TEENY_SPRINT_SPEED }
  }
  return {
    mode: 'trail',
    speed: Math.min(TEENY_SPRINT_SPEED, 2 + (gap - TEENY_FOLLOW_STOP_GAP) * 3.2),
  }
}

export function shouldDisplayWorkScreen(
  busy: boolean,
  hasScreenLines: boolean,
  playerGap: number,
): boolean {
  const gap = Number.isFinite(playerGap) ? playerGap : Infinity
  return Boolean(busy && hasScreenLines && gap > POLITE)
}

export function interpolateTeenyBedPose(
  x: number,
  z: number,
  floorY: number,
  bedBlend: number,
) {
  const b = Number.isFinite(bedBlend) ? Math.max(0, Math.min(1, bedBlend)) : 0
  const safeFloor = Number.isFinite(floorY) ? floorY : 0
  const { home } = byId
  return {
    x: x + (home.x - 7.6 - x) * b,
    y: safeFloor + Math.sin(b * Math.PI) * 0.8 + b * 1.02,
    z: z + (home.z - 7.6 - z) * b,
    helloSpot: HELLO,
  }
}

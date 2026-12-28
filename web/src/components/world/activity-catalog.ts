import {
  BEDS,
  DROPS,
  GROW_SECONDS,
  HATS,
  JAM_LENGTHS,
  PADS,
  RINGS,
  RUN_PAR,
  RUN_START,
  SPARKS,
  TODO,
  type HatId,
  type Purse,
  type TodoId,
} from './activities'
import type { PlatformId } from './layout'

export type TodoEntry = (typeof TODO)[number]
export type HatEntry = (typeof HATS)[number]
export type DropTarget = (typeof DROPS)[number]

export interface PurseEconomySummary {
  sparks: number
  ownedCount: number
  unownedCount: number
  affordableUnowned: readonly HatId[]
  totalWardrobeCost: number
  remainingSparksNeeded: number
}

export interface RunCourseMetrics {
  ringCount: number
  totalDistance: number
  parSeconds: number
  requiredSpeed: number
  legDistances: readonly number[]
}

export const TODO_BY_ID: Readonly<Record<TodoId, TodoEntry>> = (() => {
  const map = Object.create(null) as Record<TodoId, TodoEntry>
  for (const item of TODO) {
    map[item.id] = Object.freeze({ ...item })
  }
  return Object.freeze(map)
})()

export const HAT_BY_ID: Readonly<Record<HatId, HatEntry>> = (() => {
  const map = Object.create(null) as Record<HatId, HatEntry>
  for (const hat of HATS) {
    map[hat.id] = Object.freeze({ ...hat })
  }
  return Object.freeze(map)
})()

export const DROP_BY_PLATFORM: Readonly<Partial<Record<PlatformId, DropTarget>>> = (() => {
  const map = Object.create(null) as Partial<Record<PlatformId, DropTarget>>
  for (const drop of DROPS) {
    map[drop.to] = Object.freeze({ ...drop })
  }
  return Object.freeze(map)
})()

export function lookupTodo(id: string): TodoEntry | null {
  if (typeof id !== 'string' || !Object.hasOwn(TODO_BY_ID, id)) return null
  return TODO_BY_ID[id as TodoId]
}

export function lookupHat(id: string): HatEntry | null {
  if (typeof id !== 'string' || !Object.hasOwn(HAT_BY_ID, id)) return null
  return HAT_BY_ID[id as HatId]
}

export function lookupDropForPlatform(platformId: string): DropTarget | null {
  if (typeof platformId !== 'string' || !Object.hasOwn(DROP_BY_PLATFORM, platformId)) return null
  return DROP_BY_PLATFORM[platformId as PlatformId] ?? null
}

export function summarizePurseEconomy(purse: Purse): PurseEconomySummary {
  const safeSparks = Number.isFinite(purse.sparks) ? Math.max(0, Math.floor(purse.sparks)) : 0
  const ownedSet = new Set<HatId>(
    Array.isArray(purse.owned) ? purse.owned.filter((id): id is HatId => Object.hasOwn(HAT_BY_ID, id)) : [],
  )
  const totalWardrobeCost = HATS.reduce((sum, hat) => sum + hat.cost, 0)
  const unownedHats = HATS.filter((hat) => !ownedSet.has(hat.id))
  const unownedCost = unownedHats.reduce((sum, hat) => sum + hat.cost, 0)
  const affordableUnowned = Object.freeze(
    unownedHats.filter((hat) => hat.cost <= safeSparks).map((hat) => hat.id),
  )
  return {
    sparks: safeSparks,
    ownedCount: ownedSet.size,
    unownedCount: unownedHats.length,
    affordableUnowned,
    totalWardrobeCost,
    remainingSparksNeeded: Math.max(0, unownedCost - safeSparks),
  }
}

export function computeRunCourseMetrics(): RunCourseMetrics {
  const legs: number[] = []
  let prevX = RUN_START[0]
  let prevZ = RUN_START[1]
  let total = 0
  for (const [rx, rz] of RINGS) {
    const leg = Math.hypot(rx - prevX, rz - prevZ)
    legs.push(leg)
    total += leg
    prevX = rx
    prevZ = rz
  }
  return {
    ringCount: RINGS.length,
    totalDistance: total,
    parSeconds: RUN_PAR,
    requiredSpeed: total / RUN_PAR,
    legDistances: Object.freeze(legs),
  }
}

export function summarizeActivityTotals() {
  return Object.freeze({
    todoCount: TODO.length,
    looseSparkCount: SPARKS.length,
    jamPadCount: PADS.length,
    jamTotalNotesPlayed: JAM_LENGTHS.reduce((sum, n) => sum + n, 0),
    gardenBedCount: BEDS.length,
    gardenGrowSeconds: GROW_SECONDS,
    dropTargetCount: DROPS.length,
  })
}

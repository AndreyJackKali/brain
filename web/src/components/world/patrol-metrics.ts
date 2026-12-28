import { BRIDGES, byId, LOOP, PATROLLED, PLATFORMS, route, type PlatformId } from './layout'

export interface PlatformPatrolStatus {
  id: PlatformId
  patrolled: boolean
  inInnerLoop: boolean
  floorArea: number
  elevation: number
}

export interface BridgeSlopeSummary {
  totalBridges: number
  flatBridges: number
  slopedBridges: number
  maxAbsGrade: number
  totalBridgeSpan: number
}

export interface SafeHavenResult {
  target: PlatformId
  hops: number
  path: readonly PlatformId[]
}

const LOOP_SET = new Set<PlatformId>(LOOP)
const PATROL_SET = new Set<PlatformId>(PATROLLED)

export const PATROL_BY_PLATFORM: Readonly<Record<PlatformId, PlatformPatrolStatus>> = (() => {
  const map = Object.create(null) as Record<PlatformId, PlatformPatrolStatus>
  for (const p of PLATFORMS) {
    map[p.id] = Object.freeze({
      id: p.id,
      patrolled: PATROL_SET.has(p.id),
      inInnerLoop: LOOP_SET.has(p.id),
      floorArea: p.w * p.d,
      elevation: p.y,
    })
  }
  return Object.freeze(map)
})()

export function lookupPatrolStatus(platformId: string): PlatformPatrolStatus | null {
  if (typeof platformId !== 'string' || !Object.hasOwn(PATROL_BY_PLATFORM, platformId)) return null
  return PATROL_BY_PLATFORM[platformId as PlatformId]
}

export function summarizeBridgeSlopes(): BridgeSlopeSummary {
  let flatBridges = 0
  let slopedBridges = 0
  let maxAbsGrade = 0
  let totalBridgeSpan = 0
  for (const b of BRIDGES) {
    const span = Math.max(0, b.to - b.from)
    const dy = Math.abs(b.y1 - b.y0)
    totalBridgeSpan += span
    if (dy === 0) {
      flatBridges += 1
    } else {
      slopedBridges += 1
      const grade = span > 0 ? dy / span : 0
      if (grade > maxAbsGrade) maxAbsGrade = grade
    }
  }
  return Object.freeze({
    totalBridges: BRIDGES.length,
    flatBridges,
    slopedBridges,
    maxAbsGrade,
    totalBridgeSpan,
  })
}

export function findNearestSafeHaven(fromId: string): SafeHavenResult | null {
  if (typeof fromId !== 'string' || !Object.hasOwn(byId, fromId)) return null
  const origin = fromId as PlatformId
  if (!PATROL_SET.has(origin)) {
    return Object.freeze({ target: origin, hops: 0, path: Object.freeze([origin]) })
  }
  let best: SafeHavenResult | null = null
  for (const candidate of PLATFORMS) {
    if (PATROL_SET.has(candidate.id)) continue
    const path = route(origin, candidate.id)
    if (path.length === 0) continue
    const hops = path.length - 1
    if (!best || hops < best.hops) {
      best = Object.freeze({
        target: candidate.id,
        hops,
        path: Object.freeze([...path]),
      })
    }
  }
  return best
}

import { groundAt, platformAt, type PlatformId } from './layout'
import { findPath } from './paths'

export interface FootRouteSummary {
  reachable: boolean
  waypoints: [number, number][]
  planarDistance: number
  spatialDistance: number
  maxTurnRadians: number
  terraces: PlatformId[]
}

const normZero = (n: number): number => (n === 0 ? 0 : n)

const validPoint = (pt: readonly [number, number]): boolean =>
  Array.isArray(pt) && pt.length >= 2 && Number.isFinite(pt[0]) && Number.isFinite(pt[1])

export function polylinePlanarDistance(points: readonly (readonly [number, number])[]): number {
  if (!Array.isArray(points) || points.length < 2) return 0
  let total = 0
  for (let i = 1; i < points.length; i++) {
    if (!validPoint(points[i - 1]) || !validPoint(points[i])) return Number.NaN
    total += Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1])
  }
  return normZero(total)
}

export function polylineSpatialDistance(points: readonly (readonly [number, number])[]): number {
  if (!Array.isArray(points) || points.length < 2) return 0
  let total = 0
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1]
    const b = points[i]
    if (!validPoint(a) || !validPoint(b)) return Number.NaN
    const ya = groundAt(a[0], a[1]) ?? 0
    const yb = groundAt(b[0], b[1]) ?? 0
    total += Math.hypot(b[0] - a[0], yb - ya, b[1] - a[1])
  }
  return normZero(total)
}

export function polylineMaxTurnRadians(points: readonly (readonly [number, number])[]): number {
  if (!Array.isArray(points) || points.length < 3) return 0
  let maxTurn = 0
  for (let i = 1; i < points.length - 1; i++) {
    const prev = points[i - 1]
    const curr = points[i]
    const next = points[i + 1]
    if (!validPoint(prev) || !validPoint(curr) || !validPoint(next)) return Number.NaN
    const ux = curr[0] - prev[0]
    const uz = curr[1] - prev[1]
    const vx = next[0] - curr[0]
    const vz = next[1] - curr[1]
    const lu = Math.hypot(ux, uz)
    const lv = Math.hypot(vx, vz)
    if (lu === 0 || lv === 0) continue
    const cos = Math.min(1, Math.max(-1, (ux * vx + uz * vz) / (lu * lv)))
    const angle = Math.acos(cos)
    if (angle > maxTurn) maxTurn = angle
  }
  return normZero(maxTurn)
}

export function routeTerraceSequence(points: readonly (readonly [number, number])[]): PlatformId[] {
  if (!Array.isArray(points)) return []
  const seq: PlatformId[] = []
  for (const pt of points) {
    if (!validPoint(pt)) continue
    const p = platformAt(pt[0], pt[1])
    if (p && seq[seq.length - 1] !== p.id) {
      seq.push(p.id)
    }
  }
  return seq
}

export function summarizeFootRoute(
  from: readonly [number, number],
  to: readonly [number, number],
): FootRouteSummary {
  if (!validPoint(from) || !validPoint(to)) {
    return { reachable: false, waypoints: [], planarDistance: 0, spatialDistance: 0, maxTurnRadians: 0, terraces: [] }
  }
  const waypoints = findPath(from, to)
  if (waypoints.length === 0) {
    return { reachable: false, waypoints: [], planarDistance: 0, spatialDistance: 0, maxTurnRadians: 0, terraces: [] }
  }
  const full: [number, number][] = [[normZero(from[0]), normZero(from[1])], ...waypoints]
  return {
    reachable: true,
    waypoints,
    planarDistance: polylinePlanarDistance(full),
    spatialDistance: polylineSpatialDistance(full),
    maxTurnRadians: polylineMaxTurnRadians(full),
    terraces: routeTerraceSequence(full),
  }
}

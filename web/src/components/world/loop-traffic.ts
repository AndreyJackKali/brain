import { LOOP, haulLoop, strollLoop, type PlatformId } from './layout'

export interface LoopRingStation {
  readonly platformId: PlatformId
  readonly index: number
  readonly clockwiseNext: PlatformId
  readonly counterClockwisePrev: PlatformId
}

export interface LoopSamplePoint {
  readonly x: number
  readonly z: number
  readonly yaw: number
}

const buildLoopRingIndex = (): Readonly<Record<string, LoopRingStation>> => {
  const index = Object.create(null) as Record<string, LoopRingStation>
  const n = LOOP.length
  LOOP.forEach((id, i) => {
    index[id] = Object.freeze({
      platformId: id,
      index: i,
      clockwiseNext: LOOP[(i + 1) % n],
      counterClockwisePrev: LOOP[(i - 1 + n) % n],
    })
  })
  return Object.freeze(index)
}

export const LOOP_RING_INDEX = buildLoopRingIndex()

export function polylinePerimeter(points: readonly (readonly [number, number])[], closed = true): number {
  if (!Array.isArray(points) || points.length < 2) return 0
  let total = 0
  const limit = closed ? points.length : points.length - 1
  for (let i = 0; i < limit; i += 1) {
    const [ax, az] = points[i]
    const [bx, bz] = points[(i + 1) % points.length]
    if (![ax, az, bx, bz].every(Number.isFinite)) return 0
    total += Math.hypot(bx - ax, bz - az)
  }
  return Number(total.toFixed(4))
}

export function sampleClosedLoop(
  points: readonly (readonly [number, number])[],
  distanceAlong: number,
): LoopSamplePoint | null {
  const perimeter = polylinePerimeter(points, true)
  if (perimeter <= 0 || !Number.isFinite(distanceAlong)) return null
  let target = distanceAlong % perimeter
  if (target < 0) target += perimeter
  for (let i = 0; i < points.length; i += 1) {
    const [ax, az] = points[i]
    const [bx, bz] = points[(i + 1) % points.length]
    const seg = Math.hypot(bx - ax, bz - az)
    if (seg <= 0) continue
    if (target <= seg || i === points.length - 1) {
      const t = Math.min(1, target / seg)
      return Object.freeze({
        x: Number((ax + (bx - ax) * t).toFixed(4)),
        z: Number((az + (bz - az) * t).toFixed(4)),
        yaw: Number(Math.atan2(bx - ax, bz - az).toFixed(4)),
      })
    }
    target -= seg
  }
  return null
}

export function haulerTrackPerimeter(reverse = false, lane = 0.95): number {
  const safeLane = Number.isFinite(lane) && lane > 0 ? lane : 0.95
  return polylinePerimeter(haulLoop(Boolean(reverse), safeLane), true)
}

export function strollCorridorPerimeter(a: PlatformId, b: PlatformId, lane = 0.95): number {
  const safeLane = Number.isFinite(lane) && lane > 0 ? lane : 0.95
  return polylinePerimeter(strollLoop(a, b, safeLane), true)
}

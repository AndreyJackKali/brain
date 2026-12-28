import { byId, route, type PlatformId } from './layout'
import { NEEDED, TEARS, WARDENS_WAKE, type Progress } from './story'

export interface TearWaypoint {
  readonly id: string
  readonly on: PlatformId
  readonly name: string
  readonly worldX: number
  readonly worldY: number
  readonly worldZ: number
}

export interface TearCompassReading {
  readonly tear: TearWaypoint
  readonly distance: number
  readonly bearingYaw: number
  readonly bridgeHops: number | null
}

export interface AlertTransition {
  readonly beforeCount: number
  readonly afterCount: number
  readonly wardensJustWoke: boolean
  readonly gateJustOpened: boolean
}

const buildTearCatalog = (): Readonly<Record<string, TearWaypoint>> => {
  const map = Object.create(null) as Record<string, TearWaypoint>
  for (const tear of TEARS) {
    const p = byId[tear.on]
    map[tear.id] = Object.freeze({
      id: tear.id,
      on: tear.on,
      name: tear.name,
      worldX: p.x + tear.x,
      worldY: p.y,
      worldZ: p.z + tear.z,
    })
  }
  return Object.freeze(map)
}

export const TEAR_CATALOG = buildTearCatalog()

export function remainingTears(progress: Progress | null | undefined): readonly TearWaypoint[] {
  const seen = new Set<string>()
  if (Array.isArray(progress?.found)) {
    for (const id of progress.found) {
      if (typeof id === 'string' && Object.prototype.hasOwnProperty.call(TEAR_CATALOG, id)) {
        seen.add(id)
      }
    }
  }
  const list: TearWaypoint[] = []
  for (const tear of TEARS) {
    if (!seen.has(tear.id)) list.push(TEAR_CATALOG[tear.id])
  }
  return Object.freeze(list)
}

export function nearestUnfoundTear(
  progress: Progress | null | undefined,
  x: number,
  z: number,
  fromPlatform?: PlatformId | null,
): TearCompassReading | null {
  if (!Number.isFinite(x) || !Number.isFinite(z)) return null
  const left = remainingTears(progress)
  if (left.length === 0) return null
  const validFrom =
    typeof fromPlatform === 'string' && Object.prototype.hasOwnProperty.call(byId, fromPlatform)
      ? fromPlatform
      : null
  let best: TearCompassReading | null = null
  for (const tear of left) {
    const dx = tear.worldX - x
    const dz = tear.worldZ - z
    const distance = Math.hypot(dx, dz)
    if (best === null || distance < best.distance) {
      const path = validFrom ? route(validFrom, tear.on) : []
      best = Object.freeze({
        tear,
        distance: Number(distance.toFixed(4)),
        bearingYaw: Number(Math.atan2(dx, dz).toFixed(4)),
        bridgeHops: validFrom ? Math.max(0, path.length - 1) : null,
      })
    }
  }
  return best
}

export function wardenAlertTransition(
  before: Progress | null | undefined,
  after: Progress | null | undefined,
): AlertTransition {
  const beforeCount = TEARS.length - remainingTears(before).length
  const afterCount = TEARS.length - remainingTears(after).length
  return Object.freeze({
    beforeCount,
    afterCount,
    wardensJustWoke: beforeCount < WARDENS_WAKE && afterCount >= WARDENS_WAKE,
    gateJustOpened: beforeCount < NEEDED && afterCount >= NEEDED,
  })
}

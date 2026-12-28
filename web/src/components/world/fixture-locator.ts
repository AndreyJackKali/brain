import { byId, type PlatformId } from './layout'
import { FIXTURES, fixtureLine } from './story'

export interface WorldFixtureEntry {
  readonly index: number
  readonly on: PlatformId
  readonly prompt: string
  readonly reach: number
  readonly worldX: number
  readonly worldZ: number
  readonly lineCount: number
}

const buildFixtureCatalog = (): Readonly<{
  entries: readonly WorldFixtureEntry[]
  byPlatform: Readonly<Record<string, readonly WorldFixtureEntry[]>>
}> => {
  const byPlatform = Object.create(null) as Record<string, WorldFixtureEntry[]>
  const entries: WorldFixtureEntry[] = []
  FIXTURES.forEach((f, index) => {
    const p = byId[f.on]
    const entry = Object.freeze({
      index,
      on: f.on,
      prompt: f.prompt,
      reach: f.reach,
      worldX: p.x + f.x,
      worldZ: p.z + f.z,
      lineCount: f.lines.length,
    })
    entries.push(entry)
    if (!byPlatform[f.on]) byPlatform[f.on] = []
    byPlatform[f.on].push(entry)
  })
  const frozenByPlatform = Object.create(null) as Record<string, readonly WorldFixtureEntry[]>
  for (const key of Object.keys(byPlatform)) {
    frozenByPlatform[key] = Object.freeze(byPlatform[key])
  }
  return Object.freeze({
    entries: Object.freeze(entries),
    byPlatform: Object.freeze(frozenByPlatform),
  })
}

const CATALOG = buildFixtureCatalog()

export const WORLD_FIXTURES = CATALOG.entries
export const PLATFORM_FIXTURES = CATALOG.byPlatform

export function fixturesOnPlatform(platformId: PlatformId): readonly WorldFixtureEntry[] {
  if (!Object.prototype.hasOwnProperty.call(PLATFORM_FIXTURES, platformId)) {
    return Object.freeze([])
  }
  return PLATFORM_FIXTURES[platformId]
}

export function reachableFixtureAt(
  x: number,
  z: number,
  extraPad = 0,
): (WorldFixtureEntry & { readonly distance: number }) | null {
  if (!Number.isFinite(x) || !Number.isFinite(z)) return null
  const pad = Number.isFinite(extraPad) ? Math.max(0, extraPad) : 0
  let best: (WorldFixtureEntry & { readonly distance: number }) | null = null
  for (const entry of WORLD_FIXTURES) {
    const dist = Math.hypot(entry.worldX - x, entry.worldZ - z)
    if (dist <= entry.reach + pad && (best === null || dist < best.distance)) {
      best = Object.freeze({ ...entry, distance: Number(dist.toFixed(4)) })
    }
  }
  return best
}

export function describeFixtureSpot(index: number, pick: number): {
  readonly prompt: string
  readonly line: string
  readonly worldX: number
  readonly worldZ: number
} | null {
  if (!Number.isInteger(index) || index < 0 || index >= FIXTURES.length) return null
  const entry = WORLD_FIXTURES[index]
  return Object.freeze({
    prompt: entry.prompt,
    line: fixtureLine(FIXTURES[index], Number.isFinite(pick) ? pick : 0),
    worldX: entry.worldX,
    worldZ: entry.worldZ,
  })
}

import { CAGE_CENTRE, CAGE_RADIUS } from './cage'

export type CageTintId = 'gold' | 'cyan' | 'green' | 'violet' | 'amber'

export interface CageTintEntry {
  id: CageTintId
  hex: string
  boostScalar: number
}

export interface GeodesicTopology {
  detail: number
  vertices: number
  edges: number
  faces: number
}

export interface OuterCageSlot {
  index: number
  gridX: number
  gridZ: number
  stagger: 0 | 1
  worldX: number
  worldZ: number
}

const normZero = (n: number): number => (n === 0 ? 0 : n)

export const OUTER_CAGE_LIMIT = 160
export const OUTER_CAGE_SPACING_X = 235
export const OUTER_CAGE_SPACING_Z = 208
export const SKY_SHELL_OFFSET = 1.5

export const CAGE_TINT_BY_ID: Readonly<Record<CageTintId, CageTintEntry>> = (() => {
  const entries: readonly CageTintEntry[] = [
    { id: 'gold', hex: '#ffd23d', boostScalar: 1.6 },
    { id: 'cyan', hex: '#4cc9ff', boostScalar: 1.6 },
    { id: 'green', hex: '#6fdc3c', boostScalar: 1.6 },
    { id: 'violet', hex: '#b06bff', boostScalar: 1.6 },
    { id: 'amber', hex: '#ffa02e', boostScalar: 1.6 },
  ]
  const map = Object.create(null) as Record<CageTintId, CageTintEntry>
  for (const entry of entries) {
    map[entry.id] = Object.freeze({ ...entry })
  }
  return Object.freeze(map)
})()

export function lookupCageTint(id: string): CageTintEntry | null {
  if (typeof id !== 'string' || !Object.hasOwn(CAGE_TINT_BY_ID, id)) return null
  return CAGE_TINT_BY_ID[id as CageTintId]
}

/**
 * In Three.js IcosahedronGeometry(radius, detail), each detail step subdivides
 * each of the 20 base triangles into (detail + 1)^2 sub-triangles? Wait:
 * Three.js PolyhedronGeometry subdivides each triangle edge into `cols = detail + 1`
 * segments, producing `cols * cols` triangles per base face!
 */
export function computeIcosahedronTopology(detail: number): GeodesicTopology | null {
  if (!Number.isInteger(detail) || detail < 0 || detail > 12) return null
  const cols = detail + 1
  const faces = 20 * cols * cols
  const edges = 30 * cols * cols
  const vertices = 10 * cols * cols + 2
  return Object.freeze({ detail, vertices, edges, faces })
}

export function buildOuterCageLattice(): readonly OuterCageSlot[] {
  const slots: OuterCageSlot[] = []
  let n = 0
  for (let gx = -6; gx <= 6 && n < OUTER_CAGE_LIMIT; gx++) {
    for (let gz = -6; gz <= 5 && n < OUTER_CAGE_LIMIT; gz++) {
      if (gx === 0 && gz === 0) continue
      const stagger = (((gz % 2) + 2) % 2) as 0 | 1
      slots.push(
        Object.freeze({
          index: n,
          gridX: gx,
          gridZ: gz,
          stagger,
          worldX: normZero((gx + stagger * 0.5) * OUTER_CAGE_SPACING_X),
          worldZ: normZero(CAGE_CENTRE.z + gz * OUTER_CAGE_SPACING_Z),
        }),
      )
      n++
    }
  }
  return Object.freeze(slots)
}

export function nearestOuterCages(
  x: number,
  z: number,
  limit = 3,
): readonly (OuterCageSlot & { planarDistance: number })[] {
  if (!Number.isFinite(x) || !Number.isFinite(z) || !Number.isFinite(limit) || limit <= 0) return []
  const cap = Math.max(1, Math.floor(limit))
  return buildOuterCageLattice()
    .map((slot) => ({
      ...slot,
      planarDistance: Math.hypot(slot.worldX - x, slot.worldZ - z),
    }))
    .sort((a, b) => a.planarDistance - b.planarDistance || a.index - b.index)
    .slice(0, cap)
}

export function cageShellRadii() {
  return Object.freeze({
    innerBarsRadius: CAGE_RADIUS,
    skyPanesRadius: CAGE_RADIUS + SKY_SHELL_OFFSET,
    centre: Object.freeze({ x: CAGE_CENTRE.x, y: CAGE_CENTRE.y, z: CAGE_CENTRE.z }),
  })
}

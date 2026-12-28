import {
  BRIDGES,
  byId,
  FOOTPRINT,
  LOOP,
  PATROLLED,
  PLATFORMS,
  PROPS,
  route,
  type Platform,
  type PlatformId,
  type PropKind,
} from './layout'

export interface BridgeNeighbor {
  neighbor: PlatformId
  axis: 'x' | 'z'
  span: number
  elevationDelta: number
}

export interface TerracePropSummary {
  id: PlatformId
  totalProps: number
  occupiedArea: number
  countsByKind: Readonly<Partial<Record<PropKind, number>>>
}

const normZero = (n: number): number => (n === 0 ? 0 : n)

export const TERRACE_BY_ID: Readonly<Record<PlatformId, Platform>> = (() => {
  const map = Object.create(null) as Record<PlatformId, Platform>
  for (const p of PLATFORMS) {
    map[p.id] = p
  }
  return Object.freeze(map)
})()

const PATROLLED_SET = new Set<PlatformId>(PATROLLED)
const LOOP_SET = new Set<PlatformId>(LOOP)

export function isValidTerrace(id: string): id is PlatformId {
  return typeof id === 'string' && Object.hasOwn(TERRACE_BY_ID, id)
}

export function isWardenPatrolled(id: string): boolean {
  return isValidTerrace(id) && PATROLLED_SET.has(id)
}

export function isInnerLoopTerrace(id: string): boolean {
  return isValidTerrace(id) && LOOP_SET.has(id)
}

export function neighborsOfTerrace(id: string): BridgeNeighbor[] {
  if (!isValidTerrace(id)) return []
  const here = byId[id]
  const out: BridgeNeighbor[] = []
  for (const b of BRIDGES) {
    if (b.a !== id && b.b !== id) continue
    const neighbor = b.a === id ? b.b : b.a
    const other = byId[neighbor]
    out.push({
      neighbor,
      axis: b.axis,
      span: normZero(b.to - b.from),
      elevationDelta: normZero(other.y - here.y),
    })
  }
  return out
}

export function terracePropsSummary(id: string): TerracePropSummary | null {
  if (!isValidTerrace(id)) return null
  const counts = Object.create(null) as Partial<Record<PropKind, number>>
  let totalProps = 0
  let occupiedArea = 0
  for (const prop of PROPS) {
    if (prop.on !== id) continue
    totalProps += 1
    counts[prop.kind] = (counts[prop.kind] ?? 0) + 1
    const [w, d] = FOOTPRINT[prop.kind]
    occupiedArea += w * d
  }
  return {
    id,
    totalProps,
    occupiedArea: Number(occupiedArea.toFixed(4)),
    countsByKind: Object.freeze(counts),
  }
}

export function shortestWalkHops(from: string, to: string): number | null {
  if (!isValidTerrace(from) || !isValidTerrace(to)) return null
  if (from === to) return 0
  const path = route(from, to)
  return path.length > 0 ? path.length - 1 : null
}

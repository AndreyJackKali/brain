import {
  FOOTPRINT,
  PARTITIONS,
  PLATFORMS,
  PROPS,
  byId,
  type PlatformId,
  type Prop,
  type PropKind,
} from './layout'

export interface PropFootprintEntry {
  readonly kind: PropKind
  readonly width: number
  readonly depth: number
  readonly area: number
  readonly perimeter: number
}

export interface OrientedPropBounds {
  readonly kind: PropKind
  readonly on: PlatformId
  readonly worldX: number
  readonly worldZ: number
  readonly spanX: number
  readonly spanZ: number
  readonly area: number
}

export interface PlatformOccupancySummary {
  readonly platformId: PlatformId
  readonly propCount: number
  readonly partitionCount: number
  readonly propArea: number
  readonly partitionArea: number
  readonly floorArea: number
  readonly occupiedRatio: number
}

const buildFootprintCatalog = (): Readonly<Record<PropKind, PropFootprintEntry>> => {
  const catalog = Object.create(null) as Record<PropKind, PropFootprintEntry>
  for (const kind of Object.keys(FOOTPRINT) as PropKind[]) {
    const [width, depth] = FOOTPRINT[kind]
    catalog[kind] = Object.freeze({
      kind,
      width,
      depth,
      area: Number((width * depth).toFixed(4)),
      perimeter: Number((2 * (width + depth)).toFixed(4)),
    })
  }
  return Object.freeze(catalog)
}

export const PROP_FOOTPRINT_CATALOG = buildFootprintCatalog()

export function orientedPropBounds(prop: Prop): OrientedPropBounds {
  const platform = byId[prop.on]
  const [w, d] = FOOTPRINT[prop.kind]
  const rotated = ((prop.turn ?? 0) & 1) === 1
  const spanX = rotated ? d : w
  const spanZ = rotated ? w : d
  return Object.freeze({
    kind: prop.kind,
    on: prop.on,
    worldX: platform.x + prop.x,
    worldZ: platform.z + prop.z,
    spanX,
    spanZ,
    area: Number((spanX * spanZ).toFixed(4)),
  })
}

export function platformPropOccupancy(platformId: PlatformId): PlatformOccupancySummary | null {
  if (!Object.prototype.hasOwnProperty.call(byId, platformId)) return null
  const platform = byId[platformId]
  const floorArea = platform.w * platform.d
  let propCount = 0
  let propArea = 0
  for (const prop of PROPS) {
    if (prop.on !== platformId) continue
    propCount += 1
    const [w, d] = FOOTPRINT[prop.kind]
    propArea += w * d
  }
  let partitionCount = 0
  let partitionArea = 0
  for (const part of PARTITIONS) {
    if (part.on !== platformId) continue
    partitionCount += 1
    partitionArea += part.w * part.d
  }
  const totalOccupied = propArea + partitionArea
  const occupiedRatio = floorArea > 0 ? Math.min(1, Number((totalOccupied / floorArea).toFixed(6))) : 0
  return Object.freeze({
    platformId,
    propCount,
    partitionCount,
    propArea: Number(propArea.toFixed(4)),
    partitionArea: Number(partitionArea.toFixed(4)),
    floorArea,
    occupiedRatio,
  })
}

export function nearestPropOfKind(kind: PropKind, x: number, z: number): (OrientedPropBounds & { readonly distance: number }) | null {
  if (!Object.prototype.hasOwnProperty.call(PROP_FOOTPRINT_CATALOG, kind)) return null
  if (!Number.isFinite(x) || !Number.isFinite(z)) return null
  let best: (OrientedPropBounds & { readonly distance: number }) | null = null
  for (const prop of PROPS) {
    if (prop.kind !== kind) continue
    const bounds = orientedPropBounds(prop)
    const dist = Math.hypot(bounds.worldX - x, bounds.worldZ - z)
    if (best === null || dist < best.distance) {
      best = Object.freeze({ ...bounds, distance: Number(dist.toFixed(4)) })
    }
  }
  return best
}

export const TOTAL_WORLD_PLATFORM_COUNT = PLATFORMS.length

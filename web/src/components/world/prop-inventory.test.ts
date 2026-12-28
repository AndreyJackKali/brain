import { describe, expect, it } from 'vitest'
import { PROPS, byId, type PlatformId } from './layout'
import {
  PROP_FOOTPRINT_CATALOG,
  TOTAL_WORLD_PLATFORM_COUNT,
  nearestPropOfKind,
  orientedPropBounds,
  platformPropOccupancy,
} from './prop-inventory'

describe('prop-inventory selectors', () => {
  it('exposes a frozen null-prototype footprint catalog and rotates quarter-turn props', () => {
    expect(Object.getPrototypeOf(PROP_FOOTPRINT_CATALOG)).toBeNull()
    expect(Object.isFrozen(PROP_FOOTPRINT_CATALOG)).toBe(true)
    expect(PROP_FOOTPRINT_CATALOG.desk.area).toBeCloseTo(3.12, 4)
    expect(TOTAL_WORLD_PLATFORM_COUNT).toBe(21)

    const rotatedCrate = PROPS.find((p) => p.on === 'template' && p.kind === 'crates' && p.turn === 1)!
    const bounds = orientedPropBounds(rotatedCrate)
    expect(bounds.spanX).toBe(1.8)
    expect(bounds.spanZ).toBe(2)
    expect(bounds.worldX).toBeCloseTo(byId.template.x + rotatedCrate.x, 4)
  })

  it('summarises platform prop occupancy and rejects prototype keys or non-finite coordinates', () => {
    const templateOcc = platformPropOccupancy('template')
    expect(templateOcc).not.toBeNull()
    expect(templateOcc!.propCount).toBeGreaterThan(0)
    expect(templateOcc!.occupiedRatio).toBeGreaterThan(0)
    expect(templateOcc!.occupiedRatio).toBeLessThanOrEqual(1)
    expect(platformPropOccupancy('toString' as unknown as PlatformId)).toBeNull()

    const nearestDesk = nearestPropOfKind('desk', byId.template.x, byId.template.z)
    expect(nearestDesk).not.toBeNull()
    expect(nearestDesk!.kind).toBe('desk')
    expect(nearestPropOfKind('desk', Number.NaN, 0)).toBeNull()
  })
})

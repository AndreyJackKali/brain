import { describe, expect, it } from 'vitest'
import { BRIDGE_WIDTH, byId, canStand, groundAt, haulLoop, slide, strollLoop, type PlatformId } from './layout'

describe('layout partition tunneling prevention and loop lane guards', () => {
  it('prevents slide() from tunneling across 0.6-unit interior partitions on large frame deltas', () => {
    const home = byId.home
    // Partition at (home.x + 2.8, home.z - 8.2) has width 0.6 (spans home.x + 2.5 .. home.x + 3.1).
    const startX = home.x + 1.8
    const z = home.z - 8.2
    expect(canStand(startX, z, 0.5)).toBe(true)
    expect(canStand(home.x + 2.8, z, 0.5)).toBe(false)
    expect(canStand(home.x + 3.8, z, 0.5)).toBe(true)

    // A 2.0-unit step east must stop on the west side of the wall instead of teleporting to home.x + 3.8.
    const [endX, endZ] = slide(startX, z, 2.0, 0, 0.5)
    expect(endX).toBeLessThanOrEqual(home.x + 2.05)
    expect(endZ).toBeCloseTo(z, 6)
    expect(canStand(endX, endZ, 0.5)).toBe(true)
  })

  it('sanitizes non-finite origin coordinates and invalid radii in slide()', () => {
    expect(slide(Number.NaN, 6, 1, 0)).toEqual([0, 0])
    expect(slide(0, Number.POSITIVE_INFINITY, 0, 1)).toEqual([0, 0])
    expect(slide(0, 6, 1, 1, -0.5)).toEqual([0, 6])
    expect(slide(0, 6, 1, 1, Number.NaN)).toEqual([0, 6])
  })

  it('clamps non-finite or out-of-bounds lane offsets and guards unknown platform ids in loops', () => {
    for (const badLane of [Number.NaN, Number.POSITIVE_INFINITY, -5, BRIDGE_WIDTH * 10]) {
      for (const [x, z] of haulLoop(false, badLane)) {
        expect(Number.isFinite(x)).toBe(true)
        expect(Number.isFinite(z)).toBe(true)
        expect(groundAt(x, z)).not.toBeNull()
      }
      for (const [x, z] of strollLoop('template', 'grow', badLane)) {
        expect(Number.isFinite(x)).toBe(true)
        expect(Number.isFinite(z)).toBe(true)
        expect(groundAt(x, z)).not.toBeNull()
      }
    }

    expect(strollLoop('unknown' as unknown as PlatformId, 'core')).toEqual([])
    expect(strollLoop('toString' as unknown as PlatformId, 'core')).toEqual([])
    const sameTerrace = strollLoop('core', 'core', 0.95)
    expect(sameTerrace).toHaveLength(4)
    expect(new Set(sameTerrace.map(([x, z]) => `${x},${z}`)).size).toBe(4)
  })
})

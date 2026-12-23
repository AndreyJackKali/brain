import { describe, expect, it } from 'vitest'
import { canStand } from './layout'
import { findPath } from './paths'

describe('findPath', () => {
  it('routes between two clear spots and lands on the exact clear target', () => {
    const path = findPath([0, 6], [0.15, 6.2])
    expect(path.length).toBeGreaterThan(0)
    expect(path.at(-1)).toEqual([0.15, 6.2])
    for (const [x, z] of path) expect(canStand(x, z, 0.46)).toBe(true)
  })

  it('stops at the nearest clear cell when the target sits inside the shaft or void', () => {
    // [0, 3] is inside the central shaft (SHAFT_RADIUS 3.1 + WIDE 0.46), but snaps to a clear cell nearby.
    expect(canStand(0, 3, 0.46)).toBe(false)
    const toShaft = findPath([0, 6], [0, 3])
    expect(toShaft.length).toBeGreaterThan(0)
    for (const [x, z] of toShaft) expect(canStand(x, z, 0.46)).toBe(true)

    // [5, 9] sits over the void off the southern edge of the core platform (clear of the x=0 bridge), within snap reach.
    expect(canStand(5, 9, 0.46)).toBe(false)
    const toEdge = findPath([0, 6], [5, 9])
    expect(toEdge.length).toBeGreaterThan(0)
    for (const [x, z] of toEdge) expect(canStand(x, z, 0.46)).toBe(true)
  })

  it('returns an empty path instead of hanging on non-finite coordinates', () => {
    expect(findPath([Infinity, 0], [0, 6])).toEqual([])
    expect(findPath([-Infinity, 0], [0, 6])).toEqual([])
    expect(findPath([0, 6], [Infinity, 0])).toEqual([])
    expect(findPath([NaN, 0], [0, 6])).toEqual([])
    expect(findPath([0, 6], [0, NaN])).toEqual([])
  })

  it('does not duplicate the final waypoint when already on a grid-aligned clear cell', () => {
    expect(findPath([0, 6], [0, 6])).toEqual([[0, 6]])
  })
})

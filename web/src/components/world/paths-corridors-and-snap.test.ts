import { describe, expect, it, vi } from 'vitest'

describe('findPath direct sightlines, wall-snap blocking, and >30m corridor tightening', () => {
  it('pulls straight unobstructed corridors longer than 30 units into a single waypoint and normalizes -0', async () => {
    vi.resetModules()
    vi.doMock('./layout', () => ({
      canStand: (x: number, z: number) => Math.abs(x) <= 2 && z >= -25 && z <= 25,
    }))
    try {
      const { findPath } = await import('./paths')
      const longStraight = findPath([0, -20], [-0, 20])
      expect(longStraight).toEqual([[0, 20]])
      expect(Object.is(longStraight[0][0], 0)).toBe(true)
    } finally {
      vi.doUnmock('./layout')
      vi.resetModules()
    }
  })

  it('refuses to tunnel a standable origin across a thin wall when nearby grid centers sit on the far side', async () => {
    vi.resetModules()
    vi.doMock('./layout', () => ({
      // Narrow standable pocket at x in [0.18, 0.30] (no 0.5 grid center!), separated by wall at x in (0.30, 0.42)
      // from clear grid centers at x >= 0.5.
      canStand: (x: number, z: number) => {
        if (Math.abs(z) > 5) return false
        if (x >= 0.18 && x <= 0.30) return true
        if (x >= 0.45 && x <= 5) return true
        return false
      },
    }))
    try {
      const { findPath } = await import('./paths')
      // Across the wall: must return [] rather than snapping through the wall to x = 0.5.
      expect(findPath([0.24, 0], [2, 0])).toEqual([])
      // Within the narrow pocket itself: direct sightline succeeds even without a 0.5 grid center!
      expect(findPath([0.24, -1], [0.24, 1])).toEqual([[0.24, 1]])
    } finally {
      vi.doUnmock('./layout')
      vi.resetModules()
    }
  })
})

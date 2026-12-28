import { describe, expect, it, vi } from 'vitest'

describe('findPath standable destination wall-snap symmetry', () => {
  it('refuses to snap a standable destination across a thin wall while still snapping non-standable obstacle targets', async () => {
    vi.resetModules()
    vi.doMock('./layout', () => ({
      // Standable narrow pocket at x in [0.18, 0.30] (no 0.5 grid center), separated by solid wall (0.30, 0.45)
      // from main room x in [0.45, 5], plus an obstacle pillar at [2.5, 0] inside the main room.
      canStand: (x: number, z: number) => {
        if (Math.abs(z) > 5) return false
        if (x >= 0.18 && x <= 0.30) return true
        if (x >= 0.45 && x <= 5) {
          if (Math.hypot(x - 2.5, z) < 0.35) return false
          return true
        }
        return false
      },
    }))
    try {
      const { findPath } = await import('./paths')
      // Standable destination sealed behind the wall must return [] symmetrically in BOTH directions,
      // never routing to [0.5, 0] on the wrong side of the wall.
      expect(findPath([0.24, 0], [2, 0])).toEqual([])
      expect(findPath([2, 0], [0.24, 0])).toEqual([])

      // Clicking a non-standable obstacle ([2.5, 0]) inside the reachable room still snaps to a clear nearby cell.
      const toObstacle = findPath([1, 0], [2.5, 0])
      expect(toObstacle.length).toBeGreaterThan(0)
    } finally {
      vi.doUnmock('./layout')
      vi.resetModules()
    }
  })
})

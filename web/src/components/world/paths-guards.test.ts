import { describe, expect, it } from 'vitest'
import { canStand } from './layout'
import { findPath } from './paths'

describe('findPath large-coordinate range and sight-snap guards', () => {
  it('handles malformed non-tuple inputs and huge finite coordinates without throwing or hanging', () => {
    expect(findPath(null as unknown as [number, number], [0, 6])).toEqual([])
    expect(findPath([0, 6], [] as unknown as [number, number])).toEqual([])
    expect(findPath([1e16, 0], [0, 6])).toEqual([])
    expect(findPath([-1e20, 0], [0, 6])).toEqual([])
    expect(findPath([0, 6], [Number.MAX_VALUE, 0])).toEqual([])
    expect(findPath([0, 6], [0, -Number.MAX_VALUE])).toEqual([])
  })

  it('keeps every segment unobstructed when routing around the shaft to an off-grid clear point', () => {
    const target: [number, number] = [0.2, 3.65]
    expect(canStand(target[0], target[1], 0.46)).toBe(true)
    const path = findPath([0, -6], target)
    expect(path.length).toBeGreaterThan(0)
    expect(path.at(-1)).toEqual(target)
    let [px, pz] = [0, -6]
    for (const [qx, qz] of path) {
      const steps = Math.ceil(Math.hypot(qx - px, qz - pz) / 0.2)
      for (let s = 1; s <= steps; s++) {
        const t = steps ? s / steps : 1
        expect(canStand(px + (qx - px) * t, pz + (qz - pz) * t, 0.46)).toBe(true)
      }
      ;[px, pz] = [qx, qz]
    }
  })
})

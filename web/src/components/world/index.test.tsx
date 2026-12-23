import { describe, expect, it } from 'vitest'
import { computeStick, readSeen } from './index'

describe('computeStick', () => {
  it('returns zero vector when the stick bounding box has zero or negative dimensions', () => {
    expect(computeStick(50, 50, { left: 0, top: 0, width: 0, height: 100 })).toEqual({ x: 0, y: 0 })
    expect(computeStick(50, 50, { left: 0, top: 0, width: 100, height: 0 })).toEqual({ x: 0, y: 0 })
    expect(computeStick(50, 50, { left: 0, top: 0, width: -10, height: 100 })).toEqual({ x: 0, y: 0 })
  })

  it('normalizes offsets inside the box and clamps diagonals to unit length', () => {
    expect(computeStick(50, 50, { left: 0, top: 0, width: 100, height: 100 })).toEqual({ x: 0, y: 0 })
    expect(computeStick(100, 50, { left: 0, top: 0, width: 100, height: 100 })).toEqual({ x: 1, y: 0 })
    const corner = computeStick(100, 100, { left: 0, top: 0, width: 100, height: 100 })
    expect(Math.hypot(corner.x, corner.y)).toBeCloseTo(1, 6)
    expect(corner.x).toBeCloseTo(Math.SQRT1_2, 6)
    expect(corner.y).toBeCloseTo(Math.SQRT1_2, 6)
  })
})

describe('readSeen', () => {
  it('filters unknown or duplicate topic ids and survives malformed storage', () => {
    expect(readSeen(null)).toEqual([])
    expect(readSeen('not-json')).toEqual([])
    expect(readSeen('{}')).toEqual([])
    expect(readSeen(JSON.stringify(['me', 'bogus', 'me', 42, 'x']))).toEqual(['me', 'x'])
  })
})

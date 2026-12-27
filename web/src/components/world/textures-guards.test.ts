import { describe, expect, it } from 'vitest'
import { seeded, tileNoise } from './textures'

describe('textures tileNoise non-finite and fractional-frequency wrapping guards', () => {
  it('returns finite [0, 1] samples when u, v, or n are NaN or Infinity', () => {
    const noise = tileNoise(19)
    const badInputs: [number, number, number][] = [
      [0.25, 0.75, Number.NaN],
      [0.25, 0.75, Number.POSITIVE_INFINITY],
      [0.25, 0.75, Number.NEGATIVE_INFINITY],
      [Number.NaN, 0.5, 8],
      [0.5, Number.NaN, 8],
      [Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, 8],
    ]
    for (const [u, v, n] of badInputs) {
      const sample = noise(u, v, n)
      expect(Number.isFinite(sample)).toBe(true)
      expect(sample).toBeGreaterThanOrEqual(0)
      expect(sample).toBeLessThanOrEqual(1)
    }
  })

  it('wraps fractional frequencies seamlessly at u=1 and v=1 without seam tears', () => {
    const noise = tileNoise(31)
    for (const n of [4.7, 9.3, 0.4, -2.5]) {
      for (const t of [0.15, 0.48, 0.87]) {
        expect(noise(0, t, n)).toBeCloseTo(noise(1, t, n), 12)
        expect(noise(t, 0, n)).toBeCloseTo(noise(t, 1, n), 12)
      }
    }
  })

  it('produces deterministic finite sequences for non-finite seeded() inputs', () => {
    const a = seeded(Number.NaN)
    const b = seeded(Number.POSITIVE_INFINITY)
    const zero = seeded(0)
    for (let i = 0; i < 8; i++) {
      const v = zero()
      expect(a()).toBe(v)
      expect(b()).toBe(v)
    }
  })
})

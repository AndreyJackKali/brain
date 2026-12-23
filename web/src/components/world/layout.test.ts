import { describe, expect, it } from 'vitest'
import { canStand, groundAt, route, slide, type PlatformId } from './layout'

describe('layout bounds and route guards', () => {
  it('rejects negative or non-finite pad in groundAt instead of extending floors into the void', () => {
    expect(groundAt(100, 100, -200)).toBeNull()
    expect(groundAt(0, 6, -1)).toBeNull()
    expect(groundAt(0, 6, -Infinity)).toBeNull()
    expect(groundAt(0, 6, NaN)).toBeNull()
    expect(groundAt(NaN, 6, 0)).toBeNull()
    expect(groundAt(0, 6, 0)).toBe(0)
  })

  it('rejects negative or non-finite radius in canStand instead of allowing void or shaft positions', () => {
    expect(canStand(100, 100, -200)).toBe(false)
    expect(canStand(0, 0, -5)).toBe(false)
    expect(canStand(0, 6, -0.5)).toBe(false)
    expect(canStand(0, 6, NaN)).toBe(false)
    expect(canStand(0, 6, Infinity)).toBe(false)
    expect(canStand(0, 6, 0.5)).toBe(true)
  })

  it('keeps the original position when slide receives non-finite deltas', () => {
    expect(slide(0, 6, NaN, 1)).toEqual([0, 6])
    expect(slide(0, 6, 1, Infinity)).toEqual([0, 6])
    expect(slide(0, 6, -Infinity, 0)).toEqual([0, 6])
  })

  it('returns an empty route for unknown or prototype platform ids', () => {
    expect(route('unknown' as PlatformId, 'unknown' as PlatformId)).toEqual([])
    expect(route('toString' as PlatformId, 'toString' as PlatformId)).toEqual([])
    expect(route('constructor' as PlatformId, 'core')).toEqual([])
    expect(route('core', 'unknown' as PlatformId)).toEqual([])
    expect(route('core', 'core')).toEqual(['core'])
  })
})

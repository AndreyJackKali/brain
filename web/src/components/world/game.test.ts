import { describe, expect, it } from 'vitest'
import { canOrbitCamera, safeViewportSize } from './game'

describe('safeViewportSize', () => {
  it('returns null when resolved viewport width or height is non-positive or non-finite', () => {
    expect(safeViewportSize(0, 0, 0, 600)).toBeNull()
    expect(safeViewportSize(0, 0, 800, 0)).toBeNull()
    expect(safeViewportSize(-10, 500, 800, 600)).toBeNull()
    expect(safeViewportSize(Number.NaN, 500, 0, 600)).toBeNull()
  })

  it('prefers canvas dimensions when positive and falls back to window dimensions otherwise', () => {
    expect(safeViewportSize(1024, 768, 800, 600)).toEqual([1024, 768])
    expect(safeViewportSize(0, 0, 800, 600)).toEqual([800, 600])
  })
})

describe('canOrbitCamera', () => {
  it('allows camera drag and zoom only during play when no modal is open', () => {
    expect(canOrbitCamera('play', false)).toBe(true)
    expect(canOrbitCamera('play', true)).toBe(false)
    expect(canOrbitCamera('title', false)).toBe(false)
    expect(canOrbitCamera('dress', false)).toBe(false)
    expect(canOrbitCamera('leaving', false)).toBe(false)
    expect(canOrbitCamera('out', false)).toBe(false)
  })
})

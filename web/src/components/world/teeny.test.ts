import * as THREE from 'three'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { buildTeeny } from './bodies'
import { createTeeny, HELLO } from './teeny'

function mockCanvas() {
  const ctx = {
    clearRect: vi.fn(),
    fillRect: vi.fn(),
    fillText: vi.fn(),
    strokeRect: vi.fn(),
    beginPath: vi.fn(),
    moveTo: vi.fn(),
    lineTo: vi.fn(),
    stroke: vi.fn(),
    save: vi.fn(),
    restore: vi.fn(),
    fillStyle: '',
    strokeStyle: '',
    globalAlpha: 1,
    lineWidth: 1,
    font: '',
    textAlign: 'start',
    textBaseline: 'alphabetic',
  }
  const canvas = {
    width: 0,
    height: 0,
    getContext: vi.fn(() => ctx),
  }
  vi.stubGlobal('document', { createElement: vi.fn(() => canvas) })
}

function fakeBody() {
  return {
    root: new THREE.Group(),
    pose: vi.fn(),
  } as unknown as ReturnType<typeof buildTeeny>
}

const FONTS = { display: 'sans-serif', mono: 'monospace' }

describe('createTeeny', () => {
  beforeEach(() => mockCanvas())
  afterEach(() => vi.unstubAllGlobals())

  it('resets working/bound/bed/speed state on fetch so Teeny does not stay falsely working at HELLO', () => {
    const body = fakeBody()
    const teeny = createTeeny({ body, fonts: FONTS, now: () => Date.UTC(2026, 11, 23, 12, 0, 0) })
    expect(teeny.working()).toBe(true)

    teeny.fetch()
    expect([teeny.me.x, teeny.me.z]).toEqual(HELLO)
    expect(teeny.working()).toBe(false)
    expect(teeny.me.speed).toBe(0)

    // On subsequent tick while not following, she starts walking back to her duty station instead of staying stuck at HELLO.
    teeny.tick(0.1, 1, 0, 0, false, 'happy')
    expect(teeny.working()).toBe(false)
  })

  it('guards non-finite and negative dt/clock/player coords without poisoning state with NaN', () => {
    const body = fakeBody()
    const teeny = createTeeny({ body, fonts: FONTS, now: () => Date.UTC(2026, 11, 23, 12, 0, 0) })
    teeny.greet(Number.NaN)
    teeny.follow(true)

    for (const [dt, clock, px, pz] of [
      [Number.NaN, 1, 0, 0],
      [-5, 2, 0, 0],
      [Number.POSITIVE_INFINITY, Number.NaN, Number.NaN, Number.POSITIVE_INFINITY],
    ] as const) {
      teeny.tick(dt, clock, px, pz, true, 'happy')
      expect(Number.isFinite(teeny.me.x)).toBe(true)
      expect(Number.isFinite(teeny.me.z)).toBe(true)
      expect(Number.isFinite(teeny.me.yaw)).toBe(true)
      expect(Number.isFinite(teeny.me.speed)).toBe(true)
      expect(Number.isFinite(body.root.position.x)).toBe(true)
      expect(Number.isFinite(body.root.position.y)).toBe(true)
      expect(Number.isFinite(body.root.position.z)).toBe(true)
    }
  })

  it('keeps greet(Infinity) active across ticks for the title screen', () => {
    const body = fakeBody()
    const teeny = createTeeny({ body, fonts: FONTS, now: () => Date.UTC(2026, 11, 23, 12, 0, 0) })
    teeny.greet(Number.POSITIVE_INFINITY)
    teeny.tick(1, 1, 0, 0, false, 'happy')
    expect([teeny.me.x, teeny.me.z]).toEqual(HELLO)
    expect(teeny.working()).toBe(false)
  })
})

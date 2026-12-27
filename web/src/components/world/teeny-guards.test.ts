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
  vi.stubGlobal('document', { createElement: vi.fn(() => ({ width: 0, height: 0, getContext: vi.fn(() => ctx) })) })
}

function fakeBody() {
  return {
    root: new THREE.Group(),
    pose: vi.fn(),
  } as unknown as ReturnType<typeof buildTeeny>
}

const FONTS = { display: 'sans-serif', mono: 'monospace' }

describe('teeny fetch-after-greet recovery, bounded follow trail, and corrupted state recovery', () => {
  beforeEach(() => mockCanvas())
  afterEach(() => vi.unstubAllGlobals())

  it('clears active greet(Infinity) timer on fetch() so Teeny walks back to duty instead of staying frozen', () => {
    const teeny = createTeeny({ body: fakeBody(), fonts: FONTS, now: () => Date.UTC(2026, 11, 23, 12, 0, 0) })
    teeny.greet(Number.POSITIVE_INFINITY)
    teeny.tick(0.5, 1, 0, 0, false, 'happy')
    expect([teeny.me.x, teeny.me.z]).toEqual(HELLO)

    teeny.fetch()
    for (let i = 0; i < 80; i++) {
      teeny.tick(0.25, 2 + i * 0.25, 0, 0, false, 'happy')
    }
    expect(teeny.working()).toBe(true)
  })

  it('recovers from externally corrupted me coordinates and throwing now() callbacks', () => {
    let shouldThrow = false
    const teeny = createTeeny({
      body: fakeBody(),
      fonts: FONTS,
      now: () => {
        if (shouldThrow) throw new Error('clock unavailable')
        return Date.UTC(2026, 11, 23, 12, 0, 0)
      },
    })

    teeny.me.x = Number.NaN
    teeny.me.z = Number.POSITIVE_INFINITY
    teeny.me.yaw = Number.NaN
    teeny.me.speed = -10
    shouldThrow = true

    expect(() => teeny.tick(0.2, 1, 0, 0, false, 'happy')).not.toThrow()
    expect(Number.isFinite(teeny.me.x)).toBe(true)
    expect(Number.isFinite(teeny.me.z)).toBe(true)
    expect(Number.isFinite(teeny.me.yaw)).toBe(true)
    expect(teeny.me.speed).toBeGreaterThanOrEqual(0)
  })

  it('bounds follow trail backlog when dt=0 frames record hundreds of nearby player steps', () => {
    const teeny = createTeeny({ body: fakeBody(), fonts: FONTS, now: () => Date.UTC(2026, 11, 23, 12, 0, 0) })
    teeny.fetch()
    teeny.follow(true)

    // Record 300 distinct player steps within 7 units while dt = 0 so Teeny cannot consume them yet.
    for (let i = 0; i < 300; i++) {
      const angle = i * 0.45
      const r = 2.2 + (i % 5) * 0.45
      teeny.tick(0, i * 0.01, HELLO[0] + Math.cos(angle) * r, HELLO[1] + Math.sin(angle) * r, true, 'happy')
    }

    // With trail bounded to 160 entries, Teeny catches up to the player quickly once movement resumes.
    const targetX = HELLO[0] + 2.5
    const targetZ = HELLO[1]
    for (let i = 0; i < 40; i++) {
      teeny.tick(0.2, 5 + i * 0.2, targetX, targetZ, true, 'happy')
    }
    expect(Math.hypot(teeny.me.x - targetX, teeny.me.z - targetZ)).toBeLessThan(2.1)
  })
})

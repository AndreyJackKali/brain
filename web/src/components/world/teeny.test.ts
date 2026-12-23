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

  it('resets working, bound, and active movement speed on fetch', () => {
    const body = fakeBody()
    const teeny = createTeeny({ body, fonts: FONTS, now: () => Date.UTC(2026, 11, 23, 12, 0, 0) })
    expect(teeny.working()).toBe(true)

    // Move Teeny in follow mode so me.speed > 0 before calling fetch().
    teeny.follow(true)
    teeny.tick(0.25, 1, teeny.me.x + 3, teeny.me.z, true, 'happy')
    expect(teeny.me.speed).toBeGreaterThan(0)

    teeny.fetch()
    expect([teeny.me.x, teeny.me.z]).toEqual(HELLO)
    expect(teeny.me.speed).toBe(0)

    // Leave follow mode and let her walk toward duty, then fetch() again while moving.
    teeny.follow(false)
    teeny.tick(0.25, 2, 0, 0, false, 'happy')
    expect(teeny.me.speed).toBeGreaterThan(0)

    teeny.fetch()
    expect([teeny.me.x, teeny.me.z]).toEqual(HELLO)
    expect(teeny.working()).toBe(false)
    expect(teeny.me.speed).toBe(0)

    // Next tick while not following starts walking back to duty rather than staying falsely working at HELLO.
    teeny.tick(0.1, 3, 0, 0, false, 'happy')
    expect(teeny.working()).toBe(false)
  })

  it('resets sleep bed state on fetch so next rendered pose is upright at HELLO', () => {
    const body = fakeBody()
    // 08:35 UTC = 14:05 IST -> dream-midday slot (duty.asleep = true).
    const teeny = createTeeny({ body, fonts: FONTS, now: () => Date.UTC(2026, 11, 23, 8, 35, 0) })
    expect(teeny.shift().duty.asleep).toBe(true)

    teeny.tick(1, 1, 0, 0, false, 'happy')
    expect(body.root.rotation.x).toBeCloseTo(-Math.PI / 2, 5)

    teeny.fetch()
    expect([teeny.me.x, teeny.me.z]).toEqual(HELLO)
    expect(teeny.me.speed).toBe(0)

    // With bed reset to 0 and bound cleared, the next tick renders upright instead of decaying from bed = 1.
    teeny.tick(0.05, 2, 0, 0, false, 'happy')
    expect(body.root.rotation.x).toBeCloseTo(0, 5)
    expect(body.root.position.y).toBeLessThan(0.5)
  })

  it('normalizes NaN/negative greet before follow and keeps pose args and screen position finite for bad dt/clock/player coords', () => {
    const body = fakeBody()
    const teeny = createTeeny({ body, fonts: FONTS, now: () => Date.UTC(2026, 11, 23, 12, 0, 0) })
    const screen = body.root.children[0]
    expect(screen).toBeDefined()

    // Test greet(NaN) before enabling follow: hello must clamp to 0 so she walks back and resumes working.
    teeny.greet(Number.NaN)
    for (let i = 0; i < 80; i++) {
      teeny.tick(0.25, i, 0, 0, false, 'happy')
    }
    expect(teeny.working()).toBe(true)

    // Bad clock must sanitize pose() time argument (safeClock=0 -> 1) and screen.position.y (1.8).
    teeny.tick(0.1, Number.NaN, 0, 0, false, 'happy')
    const nanClockPose = vi.mocked(body.pose).mock.calls.at(-1)
    expect(nanClockPose).toBeDefined()
    expect(nanClockPose![0]).toBe(1)
    expect(Number.isFinite(nanClockPose![1])).toBe(true)
    expect(nanClockPose![2]).toBe(0)
    expect(nanClockPose![3]).toBe('happy')
    expect(Number.isFinite(screen.position.y)).toBe(true)
    expect(screen.position.y).toBeCloseTo(1.8, 5)

    // Follow mode with non-finite/negative dt, clock, and player coordinates must not poison state.
    teeny.follow(true)
    for (const [dt, clock, px, pz] of [
      [Number.NaN, 1, 0, 0],
      [-5, Number.POSITIVE_INFINITY, 0, 0],
      [Number.POSITIVE_INFINITY, Number.NaN, Number.NaN, Number.POSITIVE_INFINITY],
    ] as const) {
      teeny.tick(dt, clock, px, pz, true, 'happy')
      const poseArgs = vi.mocked(body.pose).mock.calls.at(-1)!
      expect(Number.isFinite(poseArgs[0])).toBe(true)
      expect(Number.isFinite(poseArgs[1])).toBe(true)
      expect(Number.isFinite(teeny.me.x)).toBe(true)
      expect(Number.isFinite(teeny.me.z)).toBe(true)
      expect(Number.isFinite(teeny.me.yaw)).toBe(true)
      expect(Number.isFinite(teeny.me.speed)).toBe(true)
      expect(Number.isFinite(body.root.position.x)).toBe(true)
      expect(Number.isFinite(body.root.position.y)).toBe(true)
      expect(Number.isFinite(body.root.position.z)).toBe(true)
      expect(Number.isFinite(screen.position.y)).toBe(true)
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

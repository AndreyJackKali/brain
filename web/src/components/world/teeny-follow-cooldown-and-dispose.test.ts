import * as THREE from 'three'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { buildTeeny } from './bodies'
import * as pathsMod from './paths'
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

describe('teeny unreachable follow pathing cooldown, HELLO immutability, and GPU dispose', () => {
  beforeEach(() => mockCanvas())
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('throttles findPath() to the 1s look cooldown instead of thrashing every frame when far player target is unreachable', () => {
    const findPathSpy = vi.spyOn(pathsMod, 'findPath').mockReturnValue([])
    const teeny = createTeeny({ body: fakeBody(), fonts: FONTS, now: () => Date.UTC(2026, 11, 23, 12, 0, 0) })
    teeny.fetch()
    teeny.follow(true)

    // 30 frames at 60fps (0.5s total < 1.0s cooldown) toward a far unreachable point (>7m away):
    // must search once on frame 1 and wait out the 1s cooldown rather than running A* 30 times!
    for (let frame = 0; frame < 30; frame++) {
      teeny.tick(1 / 60, frame / 60, 60, 60, true, 'happy')
    }
    expect(findPathSpy).toHaveBeenCalledTimes(1)

    // Advancing past the 1s cooldown triggers exactly one fresh retry.
    teeny.tick(0.6, 1.1, 60, 60, true, 'happy')
    expect(findPathSpy).toHaveBeenCalledTimes(2)
  })

  it('freezes HELLO coordinates and disposes floating screen geometries, materials, and CanvasTexture idempotently', () => {
    expect(Object.isFrozen(HELLO)).toBe(true)
    expect(() => {
      ;(HELLO as unknown as number[])[0] = 99
    }).toThrow(TypeError)

    const geomDispose = vi.spyOn(THREE.PlaneGeometry.prototype, 'dispose')
    const matDispose = vi.spyOn(THREE.MeshBasicMaterial.prototype, 'dispose')
    const texDispose = vi.spyOn(THREE.CanvasTexture.prototype, 'dispose')

    const body = fakeBody()
    const teeny = createTeeny({ body, fonts: FONTS, now: () => Date.UTC(2026, 11, 23, 12, 0, 0) })
    expect(body.root.children).toHaveLength(1)

    teeny.dispose()
    teeny.dispose()
    expect(body.root.children).toHaveLength(0)
    expect(geomDispose).toHaveBeenCalledTimes(2)
    expect(matDispose).toHaveBeenCalledTimes(2)
    expect(texDispose).toHaveBeenCalledTimes(1)
  })
})

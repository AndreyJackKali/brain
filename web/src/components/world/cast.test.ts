import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TodoId } from './activities'
import { createCast } from './cast'
import { byId } from './layout'
import type { MaterialName, Materials } from './materials'
import type { Sound } from './sound'

function stubCanvas() {
  const ctx = { font: '', textAlign: '', textBaseline: '', fillStyle: '', fillText: vi.fn() }
  vi.stubGlobal('document', { createElement: vi.fn(() => ({ width: 0, height: 0, getContext: vi.fn(() => ctx) })) })
}

function makeMaterials(): Materials {
  const names: MaterialName[] = ['block', 'stone', 'wood', 'metal', 'cloth', 'skin', 'gloss', 'glow', 'leaf', 'glass']
  return Object.fromEntries(names.map((n) => [n, new THREE.MeshStandardMaterial()])) as Materials
}

function makeCast() {
  stubCanvas()
  const scene = new THREE.Scene()
  const materials = makeMaterials()
  const sound: Sound = {
    start: vi.fn(), mute: vi.fn(), spark: vi.fn(), tear: vi.fn(), win: vi.fn(), thud: vi.fn(), wrong: vi.fn(), pad: vi.fn(), close: vi.fn(),
  }
  const cast = createCast({
    scene, materials, font: 'sans-serif', sound, say: vi.fn(), done: vi.fn<(id: TodoId) => void>(), withTeeny: () => false,
  })
  return { scene, cast }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('createCast', () => {
  it('returns valid thoughts for negative and non-finite pick values', () => {
    const { cast } = makeCast()
    for (const id of ['senamakel', 'drizzle', 'pixel', 'patch'] as const) {
      for (const pick of [-1, -7.3, NaN, Infinity, -Infinity]) {
        const line = cast.think(id, pick)
        expect(typeof line).toBe('string')
        expect(line.length).toBeGreaterThan(0)
      }
    }
  })

  it('ignores negative and non-finite tick inputs so Patch and cast transforms stay valid', () => {
    const { cast } = makeCast()
    const [dx, dz] = cast.dog()
    // Walk inside home near Patch to wake Patch and create a trail point
    cast.tick(0.1, 1, dx + 1, dz + 1, true)
    cast.tick(0.1, 1.1, dx + 4, dz + 4, true)
    const beforeDog = cast.dog()
    const beforeYaws = cast.everyone.map((c) => c.root.rotation.y)

    const bad: [number, number, number, number, boolean][] = [
      [-0.5, 2, dx + 4, dz + 4, true],
      [NaN, 2, dx + 4, dz + 4, true],
      [Infinity, 2, dx + 4, dz + 4, true],
      [0.1, NaN, dx + 4, dz + 4, true],
      [0.1, 2, NaN, dz + 4, true],
      [0.1, 2, dx + 4, NaN, true],
    ]
    for (const [dt, clock, px, pz, playing] of bad) {
      cast.tick(dt, clock, px, pz, playing)
    }

    expect(cast.dog()).toEqual(beforeDog)
    cast.everyone.forEach((c, i) => {
      expect(c.root.rotation.y).toBe(beforeYaws[i])
      expect(Number.isFinite(c.root.position.x)).toBe(true)
      expect(Number.isFinite(c.root.position.z)).toBe(true)
    })
  })

  it('restores Patch root transform and standing rotations immediately on reset()', () => {
    const { cast } = makeCast()
    const initialDog = cast.dog()
    const initialStandingYaws = cast.solid.map((r) => r.rotation.y)
    const pupRoot = cast.everyone.find((c) => c.id === 'patch')!.root

    // Wake Patch near its bed and move near Pixel so both Patch and Pixel turn/move
    const { home } = byId
    cast.tick(0.1, 1, initialDog[0] + 1, initialDog[1] + 1, true)
    cast.tick(0.5, 1.5, home.x + 2, home.z + 4, true)
    expect(cast.dog()).not.toEqual(initialDog)
    expect(cast.solid[2].rotation.y).not.toBe(initialStandingYaws[2])

    cast.reset()
    expect(cast.dog()).toEqual(initialDog)
    expect(pupRoot.position.x).toBe(initialDog[0])
    expect(pupRoot.position.z).toBe(initialDog[1])
    expect(pupRoot.rotation.y).toBe(-0.7)
    cast.solid.forEach((r, i) => {
      expect(r.rotation.y).toBe(initialStandingYaws[i])
    })
  })
})

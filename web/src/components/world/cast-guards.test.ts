import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TodoId } from './activities'
import { createCast } from './cast'
import type { MaterialName, Materials } from './materials'
import type { Sound } from './sound'
import { maker, type CastId } from './story'

function stubCanvas() {
  const ctx = { font: '', textAlign: '', textBaseline: '', fillStyle: '', fillText: vi.fn() }
  vi.stubGlobal('document', { createElement: vi.fn(() => ({ width: 0, height: 0, getContext: vi.fn(() => ctx) })) })
}

function makeMaterials(): Materials {
  const names: MaterialName[] = ['block', 'stone', 'wood', 'metal', 'cloth', 'skin', 'gloss', 'glow', 'leaf', 'glass']
  return Object.fromEntries(names.map((n) => [n, new THREE.MeshStandardMaterial()])) as Materials
}

function setupCast() {
  stubCanvas()
  const scene = new THREE.Scene()
  const materials = makeMaterials()
  const say = vi.fn()
  const sound: Sound = {
    start: vi.fn(), mute: vi.fn(), spark: vi.fn(), tear: vi.fn(), win: vi.fn(), thud: vi.fn(), wrong: vi.fn(), pad: vi.fn(), close: vi.fn(),
  }
  const cast = createCast({
    scene, materials, font: 'sans-serif', sound, say, done: vi.fn<(id: TodoId) => void>(), withTeeny: () => false,
  })
  return { cast, say }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('cast negative-clock raindrops, safe think lookup, and deduplicated discoveries', () => {
  it('keeps Drizzle raindrops falling beneath the cloud for negative clock values', () => {
    const { cast } = setupCast()
    const drizzleRoot = cast.everyone.find((c) => c.id === 'drizzle')!.root

    cast.tick(0.1, -2.4, 0, 0, false)

    const dropYs: number[] = []
    drizzleRoot.traverse((obj) => {
      if (obj instanceof THREE.Mesh && obj.geometry.type === 'OctahedronGeometry') {
        dropYs.push(obj.position.y)
      }
    })
    expect(dropYs.length).toBe(5)
    for (const y of dropYs) {
      expect(y).toBeLessThanOrEqual(-0.1)
      expect(y).toBeGreaterThanOrEqual(-0.46)
    }
  })

  it('returns empty string for unknown or prototype CastId in think() instead of throwing', () => {
    const { cast } = setupCast()
    for (const badId of ['unknown', 'toString', 'constructor', '__proto__']) {
      expect(cast.think(badId as unknown as CastId, 0)).toBe('')
    }
  })

  it('deduplicates and sanitizes found topic ids and recovers corrupted rotation in tick()', () => {
    const { cast, say } = setupCast()
    const spots = cast.spots(['home', 'home', '', '   '])
    spots.find((s) => s.prompt === 'talk to senamakel')!.act()
    expect(say).toHaveBeenCalledWith('senamakel', maker(1, 0))

    // Non-array runtime input must not crash spot handlers.
    const fallbackSpots = cast.spots(null as unknown as string[])
    expect(() => fallbackSpots.find((s) => s.prompt === 'ask about tomorrow')!.act()).not.toThrow()

    // Externally corrupted rotation.y recovers cleanly on tick().
    cast.solid[0].rotation.y = Number.NaN
    cast.tick(0.1, 1, 0, 0, true)
    expect(Number.isFinite(cast.solid[0].rotation.y)).toBe(true)
  })
})

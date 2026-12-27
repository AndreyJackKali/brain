import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TodoId } from './activities'
import { createCast } from './cast'
import { byId, canStand } from './layout'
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

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('cast Patch wall-collision prevention and GPU resource disposal', () => {
  it('prevents Patch from shortcut-splicing or walking through solid interior partition walls in home', () => {
    stubCanvas()
    const scene = new THREE.Scene()
    const materials = makeMaterials()
    const sound: Sound = {
      start: vi.fn(), mute: vi.fn(), spark: vi.fn(), tear: vi.fn(), win: vi.fn(), thud: vi.fn(), wrong: vi.fn(), pad: vi.fn(), close: vi.fn(),
    }
    const cast = createCast({
      scene, materials, font: 'sans-serif', sound, say: vi.fn(), done: vi.fn<(id: TodoId) => void>(), withTeeny: () => false,
    })

    const home = byId.home
    // Wake Patch near its basket at (home.x + 7.4, home.z + 8.4), walk north into the office doorway,
    // and then stand behind the solid office partition wall at x = home.x + 2.8, z = home.z - 8.2.
    cast.tick(0.1, 0.1, home.x + 5.0, home.z + 6.0, true)
    // Player walks north around the office partition, then steps behind the solid wall at (home.x + 1.6, home.z - 8.2).
    // Even with a single trail point across the wall (>2m away), Patch must never tunnel into non-standable wall space.
    for (let step = 1; step <= 40; step++) {
      cast.tick(0.1, step * 0.1, home.x + 1.6, home.z - 8.2, true)
      const [dx, dz] = cast.dog()
      expect(canStand(dx, dz, 0.28)).toBe(true)
    }
  })

  it('detaches cast roots and disposes owned geometries and materials idempotently without disposing caller materials', () => {
    stubCanvas()
    const scene = new THREE.Scene()
    const materials = makeMaterials()
    const callerMatSpy = vi.spyOn(materials.skin, 'dispose')
    const sound: Sound = {
      start: vi.fn(), mute: vi.fn(), spark: vi.fn(), tear: vi.fn(), win: vi.fn(), thud: vi.fn(), wrong: vi.fn(), pad: vi.fn(), close: vi.fn(),
    }
    const cast = createCast({
      scene, materials, font: 'sans-serif', sound, say: vi.fn(), done: vi.fn<(id: TodoId) => void>(), withTeeny: () => false,
    })
    expect(scene.children.length).toBe(6)

    const geoSpy = vi.spyOn(THREE.BufferGeometry.prototype, 'dispose')
    const matSpy = vi.spyOn(THREE.Material.prototype, 'dispose')
    cast.dispose()
    const firstGeo = geoSpy.mock.calls.length
    const firstMat = matSpy.mock.calls.length

    expect(scene.children).toHaveLength(0)
    expect(firstGeo).toBeGreaterThan(10)
    expect(firstMat).toBeGreaterThanOrEqual(6)
    expect(callerMatSpy).not.toHaveBeenCalled()

    cast.dispose()
    expect(geoSpy).toHaveBeenCalledTimes(firstGeo)
    expect(matSpy).toHaveBeenCalledTimes(firstMat)
  })
})

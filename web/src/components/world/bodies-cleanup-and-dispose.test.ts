import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { blackHoodie, buildHero, buildTeeny, Crowd, FIRST_LOOK } from './bodies'
import type { MaterialName, Materials } from './materials'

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

describe('bodies FIRST_LOOK immutability and Teeny/Crowd/Hero GPU disposal', () => {
  it('freezes FIRST_LOOK so mutating fallback look objects cannot corrupt readLook defaults', () => {
    expect(Object.isFrozen(FIRST_LOOK)).toBe(true)
    expect(() => {
      ;(FIRST_LOOK as { skin: string }).skin = '#000000'
    }).toThrow(TypeError)
  })

  it('disposes Teeny hoodie chest print texture/material and Crowd/Hero geometries idempotently without touching caller materials', () => {
    stubCanvas()
    const materials = makeMaterials()
    const callerMatDispose = vi.spyOn(materials.skin, 'dispose')

    const scene = new THREE.Scene()
    const teeny = buildTeeny(materials, undefined, blackHoodie('sans-serif'))
    const hero = buildHero(materials)
    hero.dress(FIRST_LOOK, 'crown')
    const crowd = new Crowd([{ livery: 'warden', carry: 'tablet' }], materials)
    scene.add(teeny.root, hero.root, hero.drawn, crowd.group)

    const texDispose = vi.spyOn(THREE.CanvasTexture.prototype, 'dispose')
    const geoDispose = vi.spyOn(THREE.BufferGeometry.prototype, 'dispose')
    const matDispose = vi.spyOn(THREE.Material.prototype, 'dispose')

    teeny.dispose()
    hero.dispose()
    crowd.dispose()

    const geoCount = geoDispose.mock.calls.length
    expect(scene.children).toHaveLength(0)
    expect(texDispose).toHaveBeenCalledTimes(1)
    expect(matDispose).toHaveBeenCalledTimes(1)
    expect(geoCount).toBeGreaterThanOrEqual(20)
    expect(callerMatDispose).not.toHaveBeenCalled()

    // Idempotent second calls
    teeny.dispose()
    hero.dispose()
    crowd.dispose()
    expect(texDispose).toHaveBeenCalledTimes(1)
    expect(geoDispose).toHaveBeenCalledTimes(geoCount)
  })
})

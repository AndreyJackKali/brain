import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { HatId } from './activities'
import { blackHoodie, buildHero, buildTeeny, Crowd, FIRST_LOOK } from './bodies'
import type { MaterialName, Materials } from './materials'

function makeMaterials(): Materials {
  const names: MaterialName[] = ['block', 'stone', 'wood', 'metal', 'cloth', 'skin', 'gloss', 'glow', 'leaf', 'glass']
  return Object.fromEntries(names.map((n) => [n, new THREE.MeshStandardMaterial()])) as Materials
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('bodies', () => {
  it('survives a null 2D canvas context when building Teeny with a hoodie', () => {
    vi.stubGlobal('document', { createElement: vi.fn(() => ({ width: 0, height: 0, getContext: vi.fn(() => null) })) })
    const teeny = buildTeeny(makeMaterials(), undefined, blackHoodie('sans-serif'))
    expect(teeny.trunk.children.length).toBeGreaterThan(0)
  })

  it('ignores unknown hat IDs in buildHero().dress() without throwing or setting NaN blob height', () => {
    const hero = buildHero(makeMaterials())
    hero.dress(FIRST_LOOK, 'party')
    expect(() => hero.dress(FIRST_LOOK, 'bogus-hat' as HatId)).not.toThrow()
    hero.pose(1, 0.5, 0, false)
    // Drawn group matrices must remain finite (blobAt must not be NaN)
    for (const child of hero.drawn.children) {
      const mesh = child as THREE.InstancedMesh
      for (let i = 0; i < mesh.instanceMatrix.array.length; i++) {
        expect(Number.isFinite(mesh.instanceMatrix.array[i])).toBe(true)
      }
    }
  })

  it('clamps negative speed/air/dance and ignores non-finite inputs in Teeny.pose() and Worker.pose()', () => {
    const materials = makeMaterials()
    const teeny = buildTeeny(materials)
    // Negative speed must not sink trunk below y=0 or tilt backward
    teeny.pose(1, -2, -1, 'happy')
    expect(teeny.trunk.position.y).toBeGreaterThanOrEqual(0)
    expect(teeny.trunk.rotation.x).toBeGreaterThanOrEqual(0)

    const beforeY = teeny.trunk.position.y
    for (const [t, s, a] of [[NaN, 0.5, 0], [1, NaN, 0], [1, 0.5, NaN]] as const) {
      teeny.pose(t, s, a, 'happy')
      expect(teeny.trunk.position.y).toBe(beforeY)
    }

    const crowd = new Crowd([{ livery: 'blue', carry: null }], materials)
    const [worker] = crowd.workers
    // Negative speed/dance/air must not drive trunk negative or invert pose
    worker.pose(1, -2, 0, { dance: -1, air: -1 })
    expect(worker.trunk.rotation.x).toBeGreaterThanOrEqual(0)
    expect(worker.trunk.position.y).toBeGreaterThanOrEqual(-0.01)

    const beforeWorkerY = worker.trunk.position.y
    const badWorker: [number, number, number, number, number][] = [
      [NaN, 0.5, 0, 0, 0],
      [1, NaN, 0, 0, 0],
      [1, 0.5, NaN, 0, 0],
      [1, 0.5, 0, NaN, 0],
      [1, 0.5, 0, 0, NaN],
    ]
    for (const [t, s, l, d, a] of badWorker) {
      worker.pose(t, s, l, { dance: d, air: a })
      expect(worker.trunk.position.y).toBe(beforeWorkerY)
    }
  })
})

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
    const teenyZero = buildTeeny(materials)
    const teenyAir = buildTeeny(materials)

    // Negative speed and air must match clamped zero pose across trunk, scale, arms, and floating blob
    teeny.pose(1, -2, -1, 'happy')
    teenyZero.pose(1, 0, 0, 'happy')
    teenyAir.pose(1, 0, 1, 'happy')

    expect(teeny.trunk.position.y).toBe(teenyZero.trunk.position.y)
    expect(teeny.trunk.rotation.x).toBe(teenyZero.trunk.rotation.x)
    expect(teeny.trunk.scale.toArray()).toEqual(teenyZero.trunk.scale.toArray())
    expect(teenyAir.trunk.scale.toArray()).not.toEqual(teenyZero.trunk.scale.toArray())

    const teenyBlob = teeny.trunk.children[1]
    const teenyZeroBlob = teenyZero.trunk.children[1]
    const teenyAirBlob = teenyAir.trunk.children[1]
    expect(teenyBlob.position.toArray()).toEqual(teenyZeroBlob.position.toArray())
    expect(teenyBlob.scale.toArray()).toEqual(teenyZeroBlob.scale.toArray())
    expect(teenyAirBlob.position.y).not.toBe(teenyZeroBlob.position.y)
    expect(teenyAirBlob.scale.toArray()).not.toEqual(teenyZeroBlob.scale.toArray())

    const teenyArms = teeny.trunk.children.slice(-2)
    const teenyZeroArms = teenyZero.trunk.children.slice(-2)
    const teenyAirArms = teenyAir.trunk.children.slice(-2)
    expect(teenyArms.map((a) => a.rotation.z)).toEqual(teenyZeroArms.map((a) => a.rotation.z))
    expect(teenyAirArms.map((a) => a.rotation.z)).not.toEqual(teenyZeroArms.map((a) => a.rotation.z))

    const beforeY = teeny.trunk.position.y
    for (const [t, s, a] of [[NaN, 0.5, 0], [1, NaN, 0], [1, 0.5, NaN]] as const) {
      teeny.pose(t, s, a, 'happy')
      expect(teeny.trunk.position.y).toBe(beforeY)
    }

    const crowd = new Crowd(
      [
        { livery: 'blue', carry: null },
        { livery: 'blue', carry: null },
        { livery: 'blue', carry: null },
      ],
      materials,
    )
    const [worker, workerZero, workerAir] = crowd.workers
    // Negative speed/dance/air must match clamped zero pose across trunk, arms, legs, and floating blob
    worker.pose(1, -2, 0, { dance: -1, air: -1 })
    workerZero.pose(1, 0, 0, { dance: 0, air: 0 })
    workerAir.pose(1, 0, 0, { dance: 0, air: 1 })

    expect(worker.trunk.position.y).toBe(workerZero.trunk.position.y)
    expect(worker.trunk.rotation.x).toBe(workerZero.trunk.rotation.x)
    expect(worker.trunk.rotation.z).toBe(workerZero.trunk.rotation.z)

    const workerLegs = worker.root.children.slice(1)
    const workerZeroLegs = workerZero.root.children.slice(1)
    const workerAirLegs = workerAir.root.children.slice(1)
    expect(workerLegs.map((l) => l.rotation.x)).toEqual(workerZeroLegs.map((l) => l.rotation.x))
    expect(workerAirLegs.map((l) => l.rotation.x)).not.toEqual(workerZeroLegs.map((l) => l.rotation.x))

    const workerBlob = worker.trunk.children[0]
    const workerZeroBlob = workerZero.trunk.children[0]
    const workerAirBlob = workerAir.trunk.children[0]
    expect(workerBlob.position.toArray()).toEqual(workerZeroBlob.position.toArray())
    expect(workerBlob.scale.toArray()).toEqual(workerZeroBlob.scale.toArray())
    expect(workerAirBlob.position.y).not.toBe(workerZeroBlob.position.y)
    expect(workerAirBlob.scale.toArray()).not.toEqual(workerZeroBlob.scale.toArray())

    const workerArms = worker.trunk.children.slice(1, 3)
    const workerZeroArms = workerZero.trunk.children.slice(1, 3)
    const workerAirArms = workerAir.trunk.children.slice(1, 3)
    expect(workerArms.map((a) => a.rotation.z)).toEqual(workerZeroArms.map((a) => a.rotation.z))
    expect(workerAirArms.map((a) => a.rotation.z)).not.toEqual(workerZeroArms.map((a) => a.rotation.z))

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

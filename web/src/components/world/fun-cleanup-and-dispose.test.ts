import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { BEDS, type TodoId } from './activities'
import type { Hero } from './bodies'
import { createFun } from './fun'
import { Batch } from './kit'
import type { MaterialName, Materials } from './materials'
import type { Sound } from './sound'

function makeMaterials(): Materials {
  const names: MaterialName[] = ['block', 'stone', 'wood', 'metal', 'cloth', 'skin', 'gloss', 'glow', 'leaf', 'glass']
  return Object.fromEntries(names.map((n) => [n, new THREE.MeshStandardMaterial()])) as Materials
}

function makeDeps() {
  const scene = new THREE.Scene()
  const materials = makeMaterials()
  const hero: Hero = {
    root: new THREE.Object3D(),
    drawn: new THREE.Object3D(),
    dress: vi.fn(),
    carry: vi.fn(),
    pose: vi.fn(),
  }
  const sound: Sound = {
    start: vi.fn(),
    mute: vi.fn(),
    spark: vi.fn(),
    tear: vi.fn(),
    win: vi.fn(),
    thud: vi.fn(),
    wrong: vi.fn(),
    pad: vi.fn(),
    close: vi.fn(),
  }
  return { scene, materials, hero, sound }
}

describe('createFun batch cleanup and GPU dispose', () => {
  it('disposes intermediate flower and ball Batch clones during build', () => {
    const batchDisposeSpy = vi.spyOn(Batch.prototype, 'dispose')
    try {
      const { scene, materials, hero, sound } = makeDeps()
      createFun({
        scene,
        materials,
        hero,
        sound,
        say: vi.fn(),
        award: vi.fn(),
        done: vi.fn<(id: TodoId) => void>(),
        withTeeny: () => false,
        shop: vi.fn(),
      })
      expect(batchDisposeSpy).toHaveBeenCalledTimes(BEDS.length + 1)
    } finally {
      batchDisposeSpy.mockRestore()
    }
  })

  it('detaches the fun group, disposes owned GPU assets without touching shared materials, and blocks post-dispose activity', () => {
    const { scene, materials, hero, sound } = makeDeps()
    const sharedDisposeSpies = Object.values(materials).map((m) => vi.spyOn(m, 'dispose'))
    const instancedDisposeSpy = vi.spyOn(THREE.InstancedMesh.prototype, 'dispose')
    try {
      const award = vi.fn()
      const fun = createFun({
        scene,
        materials,
        hero,
        sound,
        say: vi.fn(),
        award,
        done: vi.fn<(id: TodoId) => void>(),
        withTeeny: () => false,
        shop: vi.fn(),
      })
      expect(scene.children).toHaveLength(1)
      fun.spots().find((s) => s.prompt === 'take a box')!.act()
      expect(fun.job()).not.toBe('')

      fun.dispose()
      fun.dispose() // idempotent

      expect(scene.children).toHaveLength(0)
      expect(instancedDisposeSpy).toHaveBeenCalledTimes(1)
      expect(fun.spots()).toEqual([])
      expect(fun.job()).toBe('')
      for (const spy of sharedDisposeSpies) {
        expect(spy).not.toHaveBeenCalled()
      }
    } finally {
      instancedDisposeSpy.mockRestore()
      sharedDisposeSpies.forEach((s) => s.mockRestore())
    }
  })
})

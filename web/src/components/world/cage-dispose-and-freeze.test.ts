import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { buildCage, CAGE_CENTRE } from './cage'
import { WAVES, type Shared } from './materials'

function makeShared(): Shared {
  return {
    uTime: { value: 0 },
    uAwake: { value: 0 },
    uWave: { value: Array.from({ length: WAVES }, () => new THREE.Vector4(0, 0, 0, -1)) },
    uWaveFade: { value: Array.from({ length: WAVES }, () => 0) },
    uGlyphs: { value: new THREE.DataTexture(new Uint8Array(4), 1, 1) },
  }
}

describe('buildCage instanced disposal and immutability', () => {
  it('freezes CAGE_CENTRE so external callers cannot shift subsequent cage builds', () => {
    expect(Object.isFrozen(CAGE_CENTRE)).toBe(true)
    expect(() => {
      ;(CAGE_CENTRE as { x: number }).x = 999
    }).toThrow()
    expect(CAGE_CENTRE.x).toBe(0)
  })

  it('disposes all four InstancedMeshes, detaches the cage group, and ignores outside(true) after dispose', () => {
    const instancedDisposeSpy = vi.spyOn(THREE.InstancedMesh.prototype, 'dispose')
    try {
      const scene = new THREE.Scene()
      const cage = buildCage(makeShared())
      scene.add(cage.group)
      const far = cage.group.children.at(-1)!
      cage.outside(true)
      expect(far.visible).toBe(true)

      cage.dispose()
      cage.dispose() // idempotent

      expect(instancedDisposeSpy).toHaveBeenCalledTimes(4)
      expect(far.visible).toBe(false)
      expect(scene.children).toHaveLength(0)
      cage.outside(true)
      expect(far.visible).toBe(false)
    } finally {
      instancedDisposeSpy.mockRestore()
    }
  })
})

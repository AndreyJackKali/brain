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

describe('buildCage odd-row stagger symmetry and GPU resource disposal', () => {
  it('staggers negative and positive odd z rows in the same +0.5 direction instead of flipping across z=0', () => {
    const cage = buildCage(makeShared())
    const far = cage.group.children.at(-1) as THREE.Group
    const lines = far.children[0] as THREE.InstancedMesh
    const mat = new THREE.Matrix4()
    const pos = new THREE.Vector3()

    const xsAtNegOdd: number[] = []
    const xsAtPosOdd: number[] = []
    for (let i = 0; i < lines.count; i++) {
      lines.getMatrixAt(i, mat)
      pos.setFromMatrixPosition(mat)
      const zIndex = Math.round((pos.z - CAGE_CENTRE.z) / 208)
      if (zIndex === -1) xsAtNegOdd.push(pos.x)
      if (zIndex === 1) xsAtPosOdd.push(pos.x)
    }
    expect(xsAtNegOdd.length).toBe(13)
    expect(xsAtNegOdd.sort((a, b) => a - b)).toEqual(xsAtPosOdd.sort((a, b) => a - b))
  })

  it('disposes all owned cage geometries and materials idempotently without disposing shared uGlyphs', () => {
    const shared = makeShared()
    const glyphDispose = vi.spyOn(shared.uGlyphs.value, 'dispose')
    const cage = buildCage(shared)

    const geoSpy = vi.spyOn(THREE.BufferGeometry.prototype, 'dispose')
    const matSpy = vi.spyOn(THREE.Material.prototype, 'dispose')
    try {
      cage.dispose()
      expect(geoSpy).toHaveBeenCalledTimes(5)
      expect(matSpy).toHaveBeenCalledTimes(4)
      expect(glyphDispose).not.toHaveBeenCalled()

      // Idempotent second call
      cage.dispose()
      expect(geoSpy).toHaveBeenCalledTimes(5)
      expect(matSpy).toHaveBeenCalledTimes(4)
    } finally {
      geoSpy.mockRestore()
      matSpy.mockRestore()
      glyphDispose.mockRestore()
    }
  })
})

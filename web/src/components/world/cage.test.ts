import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { buildCage } from './cage'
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

describe('buildCage', () => {
  it('disposes the temporary IcosahedronGeometry used to derive strut edges', () => {
    const disposeSpy = vi.spyOn(THREE.IcosahedronGeometry.prototype, 'dispose')
    try {
      const cage = buildCage(makeShared())
      expect(disposeSpy).toHaveBeenCalledTimes(1)

      const far = cage.group.children.at(-1)!
      expect(far.visible).toBe(false)
      cage.outside(true)
      expect(far.visible).toBe(true)
      cage.outside(false)
      expect(far.visible).toBe(false)
    } finally {
      disposeSpy.mockRestore()
    }
  })
})

import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { Batch, boxUv, chamfer } from './kit'

describe('kit geometry helpers', () => {
  it('computes missing normals and avoids NaN UVs on trailing vertices in boxUv', () => {
    const geom = new THREE.BufferGeometry()
    // 4 vertices (not a multiple of 3) with no normal attribute attached.
    geom.setAttribute('position', new THREE.Float32BufferAttribute([
      0, 0, 0,
      1, 0, 0,
      0, 1, 0,
      1, 1, 0,
    ], 3))

    expect(() => boxUv(geom)).not.toThrow()
    const uv = geom.getAttribute('uv')
    expect(uv).toBeDefined()
    for (let i = 0; i < uv.array.length; i++) {
      expect(Number.isFinite(uv.array[i])).toBe(true)
    }
  })

  it('clamps negative or NaN cut values in chamfer so vertices stay within box bounds', () => {
    for (const cut of [-0.5, NaN]) {
      const geom = chamfer(2, 2, 2, cut)
      const pos = geom.getAttribute('position')
      expect(pos.count).toBeGreaterThan(0)
      for (let i = 0; i < pos.count; i++) {
        expect(Math.abs(pos.getX(i))).toBeLessThanOrEqual(1 + 1e-6)
        expect(Math.abs(pos.getY(i))).toBeLessThanOrEqual(1 + 1e-6)
        expect(Math.abs(pos.getZ(i))).toBeLessThanOrEqual(1 + 1e-6)
      }
    }
  })

  it('returns an empty BufferGeometry instead of crashing when Batch.geometry has no parts for a material', () => {
    const batch = new Batch()
    expect(() => batch.geometry('wood')).not.toThrow()
    const geom = batch.geometry('wood')
    expect(geom).toBeInstanceOf(THREE.BufferGeometry)
  })
})

import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { Batch, Blocks, boxUv, chamfer } from './kit'
import type { MaterialName, Materials } from './materials'

function makeMaterials(): Materials {
  const names: MaterialName[] = ['block', 'stone', 'wood', 'metal', 'cloth', 'skin', 'gloss', 'glow', 'leaf', 'glass']
  return Object.fromEntries(names.map((n) => [n, new THREE.MeshStandardMaterial()])) as Materials
}

describe('kit guards', () => {
  it('returns an empty geometry without throwing or producing NaN when chamfer dimensions are non-positive or non-finite', () => {
    for (const [w, h, d] of [
      [0, 2, 2],
      [2, -1, 2],
      [2, 2, 0],
      [NaN, 2, 2],
      [2, Infinity, 2],
      [2, 2, -Infinity],
    ] as const) {
      const geom = chamfer(w, h, d)
      expect(geom).toBeInstanceOf(THREE.BufferGeometry)
      const pos = geom.getAttribute('position')
      if (pos) {
        for (let i = 0; i < pos.array.length; i++) {
          expect(Number.isFinite(pos.array[i])).toBe(true)
        }
      }
    }
  })

  it('falls back to the default tile scale when boxUv receives non-finite scale', () => {
    const ref = boxUv(new THREE.BoxGeometry(2, 2, 2))
    const refUv = Array.from(ref.getAttribute('uv').array)

    for (const badScale of [NaN, Infinity, -Infinity]) {
      const geom = boxUv(new THREE.BoxGeometry(2, 2, 2), badScale)
      const uv = geom.getAttribute('uv')
      expect(Array.from(uv.array)).toEqual(refUv)
    }
  })

  it('computes missing normals for custom UV geometries, skips empty geometries, and sanitizes non-finite transforms in Batch and Blocks', () => {
    const batch = new Batch()
    batch.add('wood', new THREE.BufferGeometry(), '#ffffff')
    batch.add('wood', new THREE.BoxGeometry(1, 1, 1), '#885522', 0, 0, 0)

    const customUvOnly = new THREE.BufferGeometry()
    customUvOnly.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 0, 1, 0, 0, 0, 1, 0], 3))
    customUvOnly.setAttribute('uv', new THREE.Float32BufferAttribute([0, 0, 1, 0, 0, 1], 2))
    batch.add('wood', customUvOnly, '#aa7744', NaN, Infinity, -Infinity, NaN, 0, 0, NaN)

    const merged = batch.geometry('wood')
    expect(merged).toBeInstanceOf(THREE.BufferGeometry)
    for (const attrName of ['position', 'normal', 'uv', 'color']) {
      const attr = merged.getAttribute(attrName)
      expect(attr).toBeDefined()
      for (let i = 0; i < attr.array.length; i++) {
        expect(Number.isFinite(attr.array[i])).toBe(true)
      }
    }

    const group = batch.build(makeMaterials())
    expect(group.children).toHaveLength(1)

    const blocks = new Blocks(new THREE.BoxGeometry(1, 1, 1))
    blocks.add(NaN, 1, 2, 1, 1, 1, new THREE.Color('#ffffff'))
    blocks.add(1, 2, 3, 1, 1, 1, new THREE.Color('#ffffff'), NaN, Infinity)
    expect(blocks.size).toBe(1)
    const instanced = blocks.build(new THREE.MeshBasicMaterial())
    for (const v of instanced.instanceMatrix.array) {
      expect(Number.isFinite(v)).toBe(true)
    }
  })
})

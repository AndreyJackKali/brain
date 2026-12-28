import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { Batch, Blocks, boxUv } from './kit'

describe('kit owned chamfer reuse, positive boxUv scale, and Blocks.clear', () => {
  it('reuses the owned chamfer geometry in Batch.box without allocating an orphaned clone', () => {
    const batch = new Batch()
    const cloneSpy = vi.spyOn(THREE.BufferGeometry.prototype, 'clone')
    try {
      batch.box('wood', '#885522', 2, 1, 3, 1, 2, 3)
      expect(cloneSpy).not.toHaveBeenCalled()
      const merged = batch.geometry('wood')
      expect(merged.getAttribute('position').count).toBeGreaterThan(0)
      merged.dispose()
      batch.dispose()
    } finally {
      cloneSpy.mockRestore()
    }
  })

  it('falls back to default tile scale when boxUv receives zero or negative scale and supports Blocks.clear()', () => {
    const ref = boxUv(new THREE.BoxGeometry(2, 2, 2))
    const refUv = Array.from(ref.getAttribute('uv').array)
    for (const nonPositive of [0, -0, -0.55, -10]) {
      const geom = boxUv(new THREE.BoxGeometry(2, 2, 2), nonPositive)
      expect(Array.from(geom.getAttribute('uv').array)).toEqual(refUv)
    }

    const blocks = new Blocks(new THREE.BoxGeometry(1, 1, 1))
    blocks.add(0, 0, 0, 1, 1, 1, new THREE.Color('#ffffff'))
    blocks.add(2, 0, 0, 1, 1, 1, new THREE.Color('#ff0000'))
    expect(blocks.size).toBe(2)
    expect(blocks.clear()).toBe(blocks)
    expect(blocks.size).toBe(0)
  })
})

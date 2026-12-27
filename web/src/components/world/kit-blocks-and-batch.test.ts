import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { Batch, Blocks } from './kit'

describe('kit Blocks scale, scratch color isolation, and Batch guards', () => {
  it('rejects zero or negative block scales and clones scratch colors so later mutations do not overwrite earlier instances', () => {
    const blocks = new Blocks(new THREE.BoxGeometry(1, 1, 1))
    const scratch = new THREE.Color('#ff0000')
    blocks.add(0, 0, 0, 0, 1, 1, scratch)
    blocks.add(0, 0, 0, 1, -2, 1, scratch)
    blocks.add(0, 0, 0, 1, 1, 0, scratch)
    expect(blocks.size).toBe(0)

    blocks.add(1, 0, 0, 1, 1, 1, scratch)
    scratch.set('#00ff00')
    blocks.add(2, 0, 0, 1, 1, 1, scratch)
    expect(blocks.size).toBe(2)

    const mesh = blocks.build(new THREE.MeshBasicMaterial())
    const c0 = new THREE.Color()
    const c1 = new THREE.Color()
    mesh.getColorAt(0, c0)
    mesh.getColorAt(1, c1)
    expect(c0.getHex()).toBe(0xff0000)
    expect(c1.getHex()).toBe(0x00ff00)
    expect(mesh.instanceMatrix.version).toBeGreaterThan(0)
    expect(mesh.instanceColor?.version).toBeGreaterThan(0)
  })

  it('clamps negative Batch color gain to 0 and disposes buffered part geometries in Batch.dispose', () => {
    const batch = new Batch()
    batch.add('wood', new THREE.BoxGeometry(1, 1, 1), '#804020', 0, 0, 0, 0, 0, 0, -3)
    const geom = batch.geometry('wood')
    const colors = geom.getAttribute('color')
    for (let i = 0; i < colors.array.length; i++) {
      expect(colors.array[i]).toBeGreaterThanOrEqual(0)
    }

    const disposeSpy = vi.spyOn(THREE.BufferGeometry.prototype, 'dispose')
    try {
      batch.dispose()
      expect(disposeSpy).toHaveBeenCalled()
      expect(batch.geometry('wood').getAttribute('position')).toBeUndefined()
    } finally {
      disposeSpy.mockRestore()
    }
  })
})

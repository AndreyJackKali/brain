import { describe, expect, it } from 'vitest'
import { BLOCKS, BRIDGES, byId, canStand, PLATFORMS, slide } from './layout'

describe('layout zero-radius solid collision and null-prototype frozen geometry', () => {
  it('blocks radius=0 point checks and point-slides inside solid walls, partitions, and props', () => {
    const home = byId.home
    const officePartitionX = home.x + 2.8
    const officePartitionZ = home.z - 8.2

    expect(canStand(officePartitionX, officePartitionZ, 0)).toBe(false)
    expect(canStand(home.x + 1.8, officePartitionZ, 0)).toBe(true)

    const [endX, endZ] = slide(home.x + 1.8, officePartitionZ, 2.0, 0, 0)
    expect(endX).toBeLessThan(home.x + 2.5)
    expect(endZ).toBeCloseTo(officePartitionZ, 6)
    expect(canStand(endX, endZ, 0)).toBe(true)
  })

  it('exposes byId with a null prototype and freezes PLATFORMS, byId, BRIDGES, and BLOCKS', () => {
    expect(Object.getPrototypeOf(byId)).toBeNull()
    for (const proto of ['toString', 'constructor', 'valueOf', '__proto__']) {
      expect((byId as Record<string, unknown>)[proto]).toBeUndefined()
    }
    expect(Object.isFrozen(PLATFORMS)).toBe(true)
    expect(Object.isFrozen(PLATFORMS[0])).toBe(true)
    expect(Object.isFrozen(byId)).toBe(true)
    expect(Object.isFrozen(BRIDGES)).toBe(true)
    expect(Object.isFrozen(BRIDGES[0])).toBe(true)
    expect(Object.isFrozen(BLOCKS)).toBe(true)
    expect(Object.isFrozen(BLOCKS[0])).toBe(true)
  })
})

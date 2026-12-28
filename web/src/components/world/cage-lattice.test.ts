import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { CAGE_CENTRE, CAGE_RADIUS } from './cage'
import {
  buildOuterCageLattice,
  CAGE_TINT_BY_ID,
  cageShellRadii,
  computeIcosahedronTopology,
  lookupCageTint,
  nearestOuterCages,
  OUTER_CAGE_SPACING_X,
  OUTER_CAGE_SPACING_Z,
} from './cage-lattice'

describe('cage-lattice', () => {
  it('exposes a frozen null-prototype glow tint table and shell radii', () => {
    expect(Object.getPrototypeOf(CAGE_TINT_BY_ID)).toBeNull()
    expect(Object.isFrozen(CAGE_TINT_BY_ID)).toBe(true)
    expect(lookupCageTint('__proto__')).toBeNull()
    expect(lookupCageTint('gold')).toEqual({ id: 'gold', hex: '#ffd23d', boostScalar: 1.6 })
    expect(cageShellRadii()).toEqual({
      innerBarsRadius: CAGE_RADIUS,
      skyPanesRadius: CAGE_RADIUS + 1.5,
      centre: { x: CAGE_CENTRE.x, y: CAGE_CENTRE.y, z: CAGE_CENTRE.z },
    })
  })

  it('matches actual Three.js IcosahedronGeometry triangle, strut, and joint counts', () => {
    for (const detail of [0, 2, 3]) {
      const geo = new THREE.IcosahedronGeometry(CAGE_RADIUS, detail)
      const pos = geo.getAttribute('position')
      const faces = pos.count / 3
      const joints = new Set<string>()
      const edges = new Set<string>()
      const key = (v: THREE.Vector3) => `${v.x.toFixed(1)},${v.y.toFixed(1)},${v.z.toFixed(1)}`
      for (let i = 0; i < pos.count; i += 3) {
        const tri = [0, 1, 2].map((k) => new THREE.Vector3().fromBufferAttribute(pos, i + k))
        tri.forEach((a, k) => {
          const b = tri[(k + 1) % 3]
          joints.add(key(a))
          edges.add([key(a), key(b)].sort().join('|'))
        })
      }
      geo.dispose()

      expect(computeIcosahedronTopology(detail)).toEqual({
        detail,
        faces,
        edges: edges.size,
        vertices: joints.size,
      })
    }
    expect(computeIcosahedronTopology(-1)).toBeNull()
  })

  it('builds the 155-slot staggered outer cage grid excluding (0, 0) and ranks neighbours', () => {
    const lattice = buildOuterCageLattice()
    expect(lattice).toHaveLength(13 * 12 - 1)
    expect(lattice.some((s) => s.gridX === 0 && s.gridZ === 0)).toBe(false)

    const oddRow = lattice.find((s) => s.gridX === 0 && s.gridZ === -1)!
    expect(oddRow.stagger).toBe(1)
    expect(oddRow.worldX).toBe(0.5 * OUTER_CAGE_SPACING_X)
    expect(oddRow.worldZ).toBe(CAGE_CENTRE.z - OUTER_CAGE_SPACING_Z)

    const nearest = nearestOuterCages(CAGE_CENTRE.x, CAGE_CENTRE.z, 2)
    expect(nearest).toHaveLength(2)
    expect(nearest[0].planarDistance).toBeLessThanOrEqual(nearest[1].planarDistance)
  })
})

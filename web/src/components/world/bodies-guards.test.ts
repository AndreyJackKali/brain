import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { buildHero, buildTeeny, Crowd, FIRST_LOOK, readLook, SKINS, SUITS, type Look } from './bodies'
import type { MaterialName, Materials } from './materials'

function makeMaterials(): Materials {
  const names: MaterialName[] = ['block', 'stone', 'wood', 'metal', 'cloth', 'skin', 'gloss', 'glow', 'leaf', 'glass']
  return Object.fromEntries(names.map((n) => [n, new THREE.MeshStandardMaterial()])) as Materials
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('bodies guards', () => {
  it('blinks consistently at negative timestamps using true modulo', () => {
    const teeny = buildTeeny(makeMaterials())
    // -0.05 mod 3.7 === 3.65 > 3.58 -> blink frame (eye scale.y = 0.08)
    teeny.pose(-0.05, 0, 0, 'happy')
    const eyeScales = teeny.trunk.children
      .filter((c) => Math.abs(c.scale.y - 0.08) < 1e-6)
    expect(eyeScales.length).toBe(2)
  })

  it('disposes unused workerParts BufferGeometries when a Crowd omits optional parts', () => {
    const disposeSpy = vi.spyOn(THREE.BufferGeometry.prototype, 'dispose')
    // Single civilian with carry: null omits shades, crate, and tablet (3 unused merged parts)
    new Crowd([{ livery: 'blue', carry: null }], makeMaterials())
    expect(disposeSpy).toHaveBeenCalledTimes(3)
  })

  it('parses UTF-8 BOM-prefixed saved looks and falls back safely on invalid look colors in hero.dress()', () => {
    const picked: Look = { skin: SKINS[3][1], suit: SUITS[2][1] }
    expect(readLook(`\uFEFF${JSON.stringify(picked)}`)).toEqual(picked)
    expect(readLook(123 as unknown as string)).toEqual(FIRST_LOOK)

    const hero = buildHero(makeMaterials())
    expect(() => hero.dress(null as unknown as Look, null)).not.toThrow()
    hero.dress({ skin: 'not-in-palette', suit: '' }, null)
    const skinMesh = hero.drawn.children[0] as THREE.InstancedMesh
    const color = new THREE.Color()
    skinMesh.getColorAt(0, color)
    const expected = new THREE.Color(FIRST_LOOK.skin)
    expect(color.r).toBeCloseTo(expected.r)
    expect(color.g).toBeCloseTo(expected.g)
    expect(color.b).toBeCloseTo(expected.b)
  })
})

import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import type { TodoId } from './activities'
import type { Hero } from './bodies'
import { createFun, keeperAt, lightShaft } from './fun'
import { byId } from './layout'
import type { MaterialName, Materials } from './materials'
import type { Sound } from './sound'

function makeMaterials(): Materials {
  const names: MaterialName[] = ['block', 'stone', 'wood', 'metal', 'cloth', 'skin', 'gloss', 'glow', 'leaf', 'glass']
  return Object.fromEntries(names.map((n) => [n, new THREE.MeshStandardMaterial()])) as Materials
}

function makeDeps() {
  const scene = new THREE.Scene()
  const materials = makeMaterials()
  const hero: Hero = {
    root: new THREE.Object3D(),
    drawn: new THREE.Object3D(),
    dress: vi.fn(),
    carry: vi.fn(),
    pose: vi.fn(),
  }
  const sound: Sound = {
    start: vi.fn(),
    mute: vi.fn(),
    spark: vi.fn(),
    tear: vi.fn(),
    win: vi.fn(),
    thud: vi.fn(),
    wrong: vi.fn(),
    pad: vi.fn(),
    close: vi.fn(),
  }
  const fun = createFun({
    scene,
    materials,
    hero,
    sound,
    say: vi.fn(),
    award: vi.fn(),
    done: vi.fn<(id: TodoId) => void>(),
    withTeeny: () => false,
    shop: vi.fn(),
  })
  return { scene, fun, sound }
}

describe('fun jam playback, beam visibility, and finite helpers', () => {
  it('plays all round notes instead of skipping straight to play mode on a large dt hitch', () => {
    const { fun, sound } = makeDeps()
    const jamPlatform = byId.jam
    fun.spots().find((s) => s.prompt === 'start the tune')!.act()

    // One large frame spike covers the 0.7s intro wait plus all 3 round-1 notes.
    fun.tick(3.2, 1, jamPlatform.x, jamPlatform.z, 0, true)

    expect(sound.pad).toHaveBeenCalledTimes(3)
    expect(fun.job()).toContain('your turn, 3 to go')
  })

  it('lights the delivery beam immediately when picking up a box before the next tick', () => {
    const { scene, fun } = makeDeps()
    const rootGroup = scene.children[0]
    const visibleBefore = rootGroup.children.filter((c) => c.visible).length

    fun.spots().find((s) => s.prompt === 'take a box')!.act()
    const visibleAfterPickup = rootGroup.children.filter((c) => c.visible).length

    expect(visibleAfterPickup).toBe(visibleBefore + 1)
  })

  it('keeps keeperAt and lightShaft finite for non-finite or non-positive inputs', () => {
    expect(keeperAt(Number.NaN)).toBe(byId.play.z)
    expect(keeperAt(Number.POSITIVE_INFINITY)).toBe(byId.play.z)

    for (const badWide of [0, -2, Number.NaN, Number.POSITIVE_INFINITY]) {
      const mesh = lightShaft([Number.NaN, 0.5, Number.POSITIVE_INFINITY], badWide)
      const pos = mesh.geometry.getAttribute('position')
      for (let i = 0; i < pos.count; i++) {
        expect(Number.isFinite(pos.getX(i))).toBe(true)
        expect(Number.isFinite(pos.getZ(i))).toBe(true)
        expect(Math.hypot(pos.getX(i), pos.getZ(i))).toBeGreaterThan(0)
      }
      const uColor = (mesh.material as THREE.ShaderMaterial).uniforms.uColor.value as THREE.Vector3
      expect(Number.isFinite(uColor.x)).toBe(true)
      expect(Number.isFinite(uColor.y)).toBe(true)
      expect(Number.isFinite(uColor.z)).toBe(true)
    }
  })
})

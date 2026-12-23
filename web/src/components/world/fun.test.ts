import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { BALL_START, BEDS, GROW_SECONDS, PITCH, RINGS, type TodoId } from './activities'
import type { Hero } from './bodies'
import { createFun } from './fun'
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
  const say = vi.fn()
  const award = vi.fn()
  const done = vi.fn<(id: TodoId) => void>()
  const shop = vi.fn()
  const fun = createFun({ scene, materials, hero, sound, say, award, done, withTeeny: () => false, shop })
  return { scene, fun, hero, sound, say, award, done, shop }
}

describe('createFun', () => {
  it('ignores negative and non-finite tick inputs so plant scale, clocks, and ball stay valid', () => {
    const { scene, fun } = makeDeps()
    const [bx, bz] = BEDS[0]
    const bedSpot = () => fun.spots().find((s) => s.x === bx && s.z === bz)!
    // Plant then water -> growing state
    bedSpot().act()
    bedSpot().act()

    // Start the run so runClock is active
    fun.spots().find((s) => s.prompt === 'start the run')!.act()
    // Take a box so shipClock is active
    fun.spots().find((s) => s.prompt === 'take a box')!.act()

    const badTicks: [number, number, number, number, number, boolean][] = [
      [-0.5, 1, 0, 0, 0, true],
      [NaN, 1, 0, 0, 0, true],
      [Infinity, 1, 0, 0, 0, true],
      [0.1, NaN, 0, 0, 0, true],
      [0.1, 1, NaN, 0, 0, true],
      [0.1, 1, 0, NaN, 0, true],
      [0.1, 1, 0, 0, NaN, true],
    ]
    for (const [dt, clock, px, pz, speed, playing] of badTicks) {
      fun.tick(dt, clock, px, pz, speed, playing)
    }

    // Plant scale must never become NaN from (-x) ** 1.6
    const rootGroup = scene.children[0]
    rootGroup.traverse((o) => {
      expect(Number.isFinite(o.scale.x)).toBe(true)
      expect(Number.isFinite(o.scale.y)).toBe(true)
      expect(Number.isFinite(o.scale.z)).toBe(true)
    })

    // Run clock must not go negative
    expect(fun.job()).toBe(`ring 1 of ${RINGS.length} · 0.0s`)
  })

  it('guards stale or double-invoked drop-off and flowerbed spot callbacks', () => {
    const { fun, award } = makeDeps()

    // SHIP stale drop spot invoked twice must not throw on drop!.to
    fun.spots().find((s) => s.prompt === 'take a box')!.act()
    const dropSpot = fun.spots().find((s) => s.prompt === 'put it down')!
    dropSpot.act()
    expect(() => dropSpot.act()).not.toThrow()
    expect(award).toHaveBeenCalledTimes(1)

    // GROW stale bed spot invoked again while already growing must not skip to flower
    const [bx, bz] = BEDS[0]
    const plantSpot = fun.spots().find((s) => s.x === bx && s.z === bz)!
    plantSpot.act() // bare -> dry
    const waterSpot = fun.spots().find((s) => s.x === bx && s.z === bz)!
    waterSpot.act() // dry -> growing
    waterSpot.act() // stale invocation while growing must be a no-op
    // Bed should still need GROW_SECONDS to bloom and award sparks
    fun.tick(GROW_SECONDS - 1, 1, 0, 0, 0, true)
    expect(award).toHaveBeenCalledTimes(1)
    fun.tick(1.1, 2, 0, 0, 0, true)
    expect(award).toHaveBeenCalledTimes(2)
  })

  it('clears goal restart timer, plant progress, and beam/ring visibility on reset() and dropEverything()', () => {
    const { scene, fun, award } = makeDeps()

    // Pick up a box and start a run, tick so beam & rings become visible, then dropEverything() hides them immediately
    fun.spots().find((s) => s.prompt === 'take a box')!.act()
    fun.spots().find((s) => s.prompt === 'start the run')!.act()
    fun.tick(0.1, 1, 0, 0, 0, true)
    const rootGroup = scene.children[0]
    const visibleBeforeDrop = rootGroup.children.filter((c) => c.visible).length
    fun.dropEverything()
    expect(rootGroup.children.filter((c) => c.visible).length).toBeLessThan(visibleBeforeDrop - 2)
    expect(fun.job()).toBe('')

    // Partially grow a bed, then reset() must clear plant visibility and clock
    const [bx, bz] = BEDS[0]
    fun.spots().find((s) => s.x === bx && s.z === bz)!.act()
    fun.spots().find((s) => s.x === bx && s.z === bz)!.act()
    fun.tick(GROW_SECONDS - 0.5, 1, 0, 0, 0, true)

    // Score a goal so ball restart timer becomes > 0
    for (let i = 0; i < 60 && fun.ball().restart === 0; i++) {
      const b = fun.ball()
      fun.tick(0.05, 2 + i * 0.05, b.x - 0.35, b.z, 8, true)
    }
    expect(fun.ball().restart).toBeGreaterThan(0)
    expect(PITCH.line).toBeGreaterThan(BALL_START[0])
    const awardsBeforeReset = award.mock.calls.length

    fun.reset()
    expect(fun.ball().restart).toBe(0)
    expect(fun.ball().x).toBe(BALL_START[0])
    expect(fun.ball().z).toBe(BALL_START[1])

    // Re-planting and watering after reset must start from clock 0, not previous GROW_SECONDS - 0.5
    fun.spots().find((s) => s.x === bx && s.z === bz)!.act()
    fun.spots().find((s) => s.x === bx && s.z === bz)!.act()
    fun.tick(1, 10, 0, 0, 0, true)
    expect(award.mock.calls.length).toBe(awardsBeforeReset)
    expect(fun.spots().filter((s) => s.x === bx && s.z === bz)).toHaveLength(0)
  })
})

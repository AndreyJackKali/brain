import { describe, expect, it } from 'vitest'
import {
  BRIDGES, byId, canStand, FOOTPRINT, groundAt, haulLoop, LINKS, LOOP, PLATFORMS, PROPS, route, slide,
} from './layout'
import { chatter, find, gateOpen, hunted, START, TEARS, type Progress } from './story'

/** Every spot reachable on foot from the start, on a half-unit grid. */
function reach(open: boolean) {
  const key = (x: number, z: number) => `${x},${z}`
  const queue: [number, number][] = [[0, 6]]
  const seen = new Set([key(0, 6)])
  while (queue.length) {
    const [x, z] = queue.pop()!
    for (const [dx, dz] of [[0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5]]) {
      const k = key(x + dx, z + dz)
      if (seen.has(k) || !canStand(x + dx, z + dz, 0.5, open)) continue
      seen.add(k)
      queue.push([x + dx, z + dz])
    }
  }
  return [...seen].map((k) => k.split(',').map(Number))
}

describe('the map', () => {
  it('joins every bridge to both of its platforms at their own height', () => {
    expect(BRIDGES).toHaveLength(LINKS.length)
    for (const b of BRIDGES) {
      expect(b.to).toBeGreaterThan(b.from)
      const at = (s: number) => (b.axis === 'x' ? groundAt(s, b.at) : groundAt(b.at, s))
      expect([byId[b.a].y, byId[b.b].y]).toContain(at(b.from))
      expect([byId[b.a].y, byId[b.b].y]).toContain(at(b.to))
    }
  })

  it('lets me walk to every platform and stand next to every tear', () => {
    const spots = reach(false)
    for (const p of PLATFORMS) {
      expect(spots.some(([x, z]) => Math.abs(x - p.x) < p.w / 2 && Math.abs(z - p.z) < p.d / 2), p.id).toBe(true)
    }
    for (const t of TEARS) {
      const x = byId[t.on].x + t.x
      const z = byId[t.on].z + t.z
      expect(spots.some(([a, b]) => Math.hypot(a - x, b - z) < 2), t.id).toBe(true)
    }
  })

  it('keeps the front door shut until it is opened', () => {
    const door = byId.gate.z - byId.gate.d / 2 + 1
    expect(reach(false).some(([, z]) => z < door)).toBe(false)
    expect(reach(true).some(([, z]) => z < door)).toBe(true)
  })

  it('never lets a body slide off into the void', () => {
    let [x, z] = [0, 6]
    let seed = 5
    for (let i = 0; i < 4000; i++) {
      seed = (seed * 16807) % 2147483647
      const a = (seed / 2147483647) * Math.PI * 2
      ;[x, z] = slide(x, z, Math.cos(a) * 0.4, Math.sin(a) * 0.4)
      expect(groundAt(x, z)).not.toBeNull()
    }
  })

  it('keeps props on their platforms and off the way through', () => {
    for (const p of PROPS) {
      const [w, d] = (p.turn ?? 0) % 2 ? [...FOOTPRINT[p.kind]].reverse() : FOOTPRINT[p.kind]
      const on = byId[p.on]
      expect(Math.abs(p.x) + w / 2, `${p.on} ${p.kind}`).toBeLessThanOrEqual(on.w / 2)
      expect(Math.abs(p.z) + d / 2, `${p.on} ${p.kind}`).toBeLessThanOrEqual(on.d / 2)
      expect(Math.abs(p.x) - w / 2, `${p.on} ${p.kind}`).toBeGreaterThan(1.7)
      expect(Math.abs(p.z) - d / 2, `${p.on} ${p.kind}`).toBeGreaterThan(1.7)
    }
  })

  it('gives haulers a clear loop both ways', () => {
    for (const reverse of [false, true]) {
      const loop = haulLoop(reverse)
      expect(loop).toHaveLength(LOOP.length)
      loop.forEach(([x, z], i) => {
        const [nx, nz] = loop[(i + 1) % loop.length]
        for (let s = 0; s <= 1; s += 0.02) {
          expect(canStand(x + (nx - x) * s, z + (nz - z) * s, 0.45)).toBe(true)
        }
      })
    }
  })

  it('routes the wardens over bridges and never through the core', () => {
    expect(route('warden', 'plan')).toEqual(['warden', 'template', 'memory', 'plan'])
    expect(route('template', 'act')).not.toContain('core')
    expect(route('warden', 'core').at(-1)).toBe('core')
    expect(route('core', 'core')).toEqual(['core'])
  })
})

describe('waking up', () => {
  it('counts each tear once and ignores ones that do not exist', () => {
    const one = find(START, 'crate')
    expect(one.found).toEqual(['crate'])
    expect(find(one, 'crate')).toBe(one)
    expect(find(one, 'nope')).toBe(one)
  })

  it('opens the front door only after the last tear, with the wardens up before it', () => {
    let p: Progress = START
    TEARS.forEach((t, i) => {
      expect(gateOpen(p)).toBe(false)
      p = find(p, t.id)
      expect(hunted(p)).toBe(i + 1 >= 2)
    })
    expect(gateOpen(p)).toBe(true)
  })

  it('always has something for a worker to say', () => {
    for (let found = 0; found <= 5; found++) for (const n of [-3, 0, 7.9, 101]) expect(chatter(found, n)).toBeTruthy()
  })
})

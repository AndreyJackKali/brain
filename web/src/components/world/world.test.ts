import { describe, expect, it } from 'vitest'
import {
  BRIDGES, byId, canStand, FOOTPRINT, groundAt, haulLoop, LINKS, LOOP, PATROLLED, PLATFORMS, PROPS, route, slide, strollLoop,
} from './layout'
import {
  BALL_START, BEDS, COUNTER, DROPS, EMPTY_PURSE, HATS, JAM_POST, jamNotes, kick, newJam, nextDrop, PAD_RADIUS, PADS, pickHat, PICKUP, PITCH, pressPad,
  readPurse, RINGS, roll, RUN_START, SEAT, SPARKS, stranded, tend,
} from './activities'
import { HEEL, PAT } from './cast'
import { FIRST_LOOK, readLook, SKINS, SUITS } from './bodies'
import { advice, chatter, find, FIXTURES, gateOpen, hunted, maker, START, TEARS, thought, weather, type Progress } from './story'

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
      // The way from the middle to each bridge stays open.
      for (const b of BRIDGES.filter((l) => l.a === p.on || l.b === p.on)) {
        const other = byId[b.a === p.on ? b.b : b.a]
        const [along, across, half, wide] = b.axis === 'x' ? [p.x, p.z, w / 2, d / 2] : [p.z, p.x, d / 2, w / 2]
        const side = Math.sign(b.axis === 'x' ? other.x - on.x : other.z - on.z)
        const inWay = side * along + half > 0 && Math.abs(across) - wide < 1.7
        expect(inWay, `${p.on} ${p.kind} ${b.a}-${b.b}`).toBe(false)
      }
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
    for (let found = 0; found <= 5; found++) {
      for (const n of [-3, 0, 7.9, 101]) {
        expect(chatter(found, n)).toBeTruthy()
        for (const p of [null, ...PLATFORMS]) expect(thought(p?.id ?? null, found, n)).toBeTruthy()
        expect(advice(TEARS.slice(0, found).map((x) => x.id), n)).toBeTruthy()
      }
    }
  })
})

describe('things to do', () => {
  it('puts every spot where I can get to it', () => {
    const spots = reach(false)
    const close = (x: number, z: number, r: number) => spots.some(([a, b]) => Math.hypot(a - x, b - z) < r)
    for (const [x, z] of [...SPARKS, ...PADS, ...RINGS, PICKUP, RUN_START, SEAT, COUNTER, JAM_POST, BALL_START]) {
      expect(close(x, z, 0.8), `${x},${z}`).toBe(true)
    }
    for (const d of DROPS) expect(close(d.x, d.z, 0.8), d.to).toBe(true)
    for (const [x, z] of BEDS) expect(close(x, z, 2), `bed ${x},${z}`).toBe(true)
    expect(BEDS).toHaveLength(6)
  })

  it('lets me into every room of the house, up to everything in it', () => {
    const spots = reach(false)
    for (const f of FIXTURES) {
      const [x, z] = [byId[f.on].x + f.x, byId[f.on].z + f.z]
      expect(spots.some(([a, b]) => Math.hypot(a - x, b - z) < 0.8), f.prompt).toBe(true)
    }
    // Past the loop, so nobody in a suit gets in.
    expect(PATROLLED).not.toContain('home')
  })

  it('can pat a dog that is standing at heel', () => expect(PAT).toBeGreaterThan(HEEL))

  it('hides a real hint in every other weather reading', () => {
    expect(weather([], 0)).toContain(TEARS[0].on.toUpperCase())
    expect(weather(TEARS.map((t) => t.id), 0)).toContain('north')
    for (let i = 0; i < 9; i++) for (const found of [0, 5]) expect(weather([], i) && maker(found, i)).toBeTruthy()
  })

  it('keeps the strolls clear', () => {
    for (const [a, b] of [['nap', 'jam'], ['jam', 'ship'], ['swap', 'play'], ['run', 'grow']] as const) {
      const loop = strollLoop(a, b)
      loop.forEach(([x, z], i) => {
        const [nx, nz] = loop[(i + 1) % loop.length]
        for (let s = 0; s <= 1; s += 0.02) expect(canStand(x + (nx - x) * s, z + (nz - z) * s, 0.45), `${a}-${b}`).toBe(true)
      })
    }
  })

  it('puts the ball where no stroller will stand on it', () => {
    for (const [x, z] of strollLoop('swap', 'play')) expect(Math.hypot(x - BALL_START[0], z - BALL_START[1])).toBeGreaterThan(1.6)
  })

  it('leaves room to walk between the pads', () => {
    PADS.forEach(([x, z], i) => PADS.forEach(([a, b], k) => {
      if (i !== k) expect(Math.hypot(a - x, b - z)).toBeGreaterThan(PAD_RADIUS * 2 + 1)
    }))
  })

  it('plays a tune through three rounds, and a wrong pad starts the round again', () => {
    let jam = newJam(() => 0.3 + Math.random() * 0.6)
    jam.tune.forEach((n, i) => { if (i) expect(n).not.toBe(jam.tune[i - 1]) })
    const wrong = pressPad(pressPad(jam, jam.tune[0]).jam, (jam.tune[1] + 1) % 5)
    expect(wrong.result).toBe('wrong')
    expect(wrong.jam).toMatchObject({ at: 0, round: 0 })
    const heard: string[] = []
    for (let round = 0; round < 3; round++) {
      for (const n of jamNotes(jam)) {
        const next = pressPad(jam, n)
        jam = next.jam
        heard.push(next.result)
      }
    }
    expect(heard.filter((r) => r === 'round')).toHaveLength(2)
    expect(heard.at(-1)).toBe('won')
  })

  it('sells a hat once, then only takes it on and off', () => {
    expect(pickHat(EMPTY_PURSE, 'crown')).toBe(EMPTY_PURSE)
    const bought = pickHat({ ...EMPTY_PURSE, sparks: 10 }, 'party')
    expect(bought).toEqual({ sparks: 10 - HATS[0].cost, owned: ['party'], wearing: 'party' })
    const off = pickHat(bought, 'party')
    expect(off).toEqual({ ...bought, wearing: null })
    expect(pickHat(off, 'party')).toEqual(bought)
  })

  it('survives a purse that was tampered with', () => {
    for (const raw of [null, '', 'null', '[]', '{"sparks":"lots"}', '{"owned":["tiara"],"wearing":"crown"}']) {
      expect(readPurse(raw)).toEqual(EMPTY_PURSE)
    }
    const purse = { sparks: 4, owned: ['top' as const], wearing: 'top' as const }
    expect(readPurse(JSON.stringify(purse))).toEqual(purse)
  })

  it('remembers how you look, and starts over from a look it no longer has', () => {
    const look = { skin: SKINS[4][1], suit: SUITS[3][1] }
    expect(readLook(JSON.stringify(look))).toEqual(look)
    for (const raw of [null, 'null', '{"color":"#ff6b57","head":"ears"}']) expect(readLook(raw)).toEqual(FIRST_LOOK)
  })

  it('never sends two boxes running to the same place', () => {
    for (const d of DROPS) for (let r = 0; r < 1; r += 0.05) expect(nextDrop(d.to, () => r).to).not.toBe(d.to)
  })

  it('plants, waters, then leaves a bed to it', () => {
    expect(tend(tend('bare'))).toBe('growing')
    expect(tend('growing')).toBe('growing')
    expect(tend('flower')).toBe('flower')
  })

  it('scores only between the posts and never loses the ball', () => {
    const shoot = (z: number, vx: number, vz: number) => {
      const b = { x: BALL_START[0], z, vx, vz }
      for (let i = 0; i < 600; i++) {
        if (roll(b, 0.016)) return 'goal'
        expect(b.x).toBeGreaterThanOrEqual(PITCH.x0)
        expect(b.x).toBeLessThanOrEqual(PITCH.x1)
        expect(b.z).toBeGreaterThanOrEqual(PITCH.z0)
        expect(b.z).toBeLessThanOrEqual(PITCH.z1)
      }
      return 'out'
    }
    expect(shoot(0, 14, 0)).toBe('goal')
    expect(shoot(5, 14, 0)).toBe('out')
    expect(shoot(0, -30, 25)).toBe('out')
    // Left in a corner, nobody could get behind it. Left in the open, it is theirs to kick.
    expect(stranded({ x: PITCH.x0, z: PITCH.z1, vx: 0, vz: 0 })).toBe(true)
    expect(stranded({ x: PITCH.x0, z: PITCH.z1, vx: 5, vz: 0 })).toBe(false)
    expect(stranded({ x: BALL_START[0], z: BALL_START[1], vx: 0, vz: 0 })).toBe(false)
    const b = { x: 0, z: 0, vx: 0, vz: 0 }
    expect(kick(b, -0.6, 0, 0.5, 9)).toBe(true)
    expect(b.vx).toBeCloseTo(9)
    expect(kick(b, -5, 0, 0.5, 9)).toBe(false)
  })
})

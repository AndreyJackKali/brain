import { BRIDGES, byId, PROPS, type PlatformId } from './layout'

/** The things to do past the loop, as rules only: no drawing, no sound, so each can be tested. */

export const TODO = [
  { id: 'meet', text: 'Talk to Teeny' },
  { id: 'learn', text: 'Read all twelve question marks' },
  { id: 'tears', text: "Find five things that don't add up" },
  { id: 'ship', text: 'Deliver three boxes from SHIP' },
  { id: 'jam', text: 'Play the whole tune back at JAM' },
  { id: 'grow', text: 'Get all six beds flowering at GROW' },
  { id: 'goal', text: 'Get one past the keeper at PLAY' },
  { id: 'run', text: 'Beat 40 seconds at RUN' },
  { id: 'rest', text: 'Sit by the fire at REST' },
  { id: 'hat', text: 'Buy a hat at SWAP' },
  { id: 'home', text: "See the inside of Teeny's house" },
  { id: 'pat', text: 'Pat the dog' },
  { id: 'studio', text: 'Meet whoever drew all this' },
  { id: 'omen', text: 'Have your weather read at OMENS' },
  { id: 'door', text: 'Leave by the front door' },
] as const

export type TodoId = (typeof TODO)[number]['id']

export const HATS = [
  { id: 'party', name: 'Party hat', cost: 8 },
  { id: 'hard', name: 'Hard hat', cost: 12 },
  { id: 'phones', name: 'Headphones', cost: 18 },
  { id: 'top', name: 'Top hat', cost: 25 },
  { id: 'halo', name: 'Halo', cost: 35 },
  { id: 'crown', name: 'Crown', cost: 50 },
] as const

export type HatId = (typeof HATS)[number]['id']

export interface Purse { sparks: number; owned: HatId[]; wearing: HatId | null }

export const EMPTY_PURSE: Purse = Object.freeze({
  sparks: 0,
  owned: Object.freeze([]) as unknown as HatId[],
  wearing: null,
})

/** Buys a hat and puts it on. One already owned goes on or comes off. Too few sparks changes nothing. */
export function pickHat(purse: Purse, id: HatId): Purse {
  const hat = HATS.find((h) => h.id === id)
  if (!hat) return purse
  const owned = Array.isArray(purse.owned) ? [...new Set(purse.owned)] : []
  if (owned.includes(id)) return { ...purse, owned, wearing: purse.wearing === id ? null : id }
  if (!Number.isFinite(purse.sparks) || purse.sparks < hat.cost) return purse
  const sparks = Math.min(Number.MAX_SAFE_INTEGER, Math.max(0, Math.floor(purse.sparks - hat.cost)))
  return { sparks, owned: [...owned, id], wearing: id }
}

/** Reads a purse back from storage, dropping anything that isn't one. */
export function readPurse(raw: string | null): Purse {
  try {
    const text = (raw ?? '').startsWith('\uFEFF') ? (raw ?? '').slice(1) : (raw ?? '')
    const parsed: unknown = JSON.parse(text)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return EMPTY_PURSE
    const p = parsed as Partial<Purse>
    const known = (id: unknown): id is HatId => HATS.some((h) => h.id === id)
    const owned = Array.isArray(p.owned) ? [...new Set(p.owned.filter(known))] : []
    const sparks = typeof p.sparks === 'number' && Number.isFinite(p.sparks)
      ? Math.min(Number.MAX_SAFE_INTEGER, Math.max(0, Math.floor(p.sparks)))
      : 0
    return { sparks, owned, wearing: known(p.wearing) && owned.includes(p.wearing) ? p.wearing : null }
  } catch {
    return EMPTY_PURSE
  }
}

/** Loose sparks: two on every bridge but the last, one each side. */
export const SPARKS: [number, number][] = BRIDGES.filter((b) => b.b !== 'gate').flatMap((b, i) =>
  [1 / 3, 2 / 3].map((s, k): [number, number] => {
    const along = b.from + (b.to - b.from) * s
    const across = b.at + ((i + k) % 2 ? 1 : -1) * 0.8
    return b.axis === 'x' ? [along, across] : [across, along]
  }))

// --- JAM: five pads. It plays a tune, you walk it back. Three rounds, each one note longer.

export const PADS: [number, number][] = Array.from({ length: 5 }, (_, i) => {
  const a = -Math.PI / 2 + Math.PI / 5 + (i * Math.PI * 2) / 5
  return [byId.jam.x + Math.cos(a) * 4.1, byId.jam.z + Math.sin(a) * 4.1]
})
export const PAD_RADIUS = 1.05
export const JAM_LENGTHS = [3, 4, 5]

export interface Jam { tune: number[]; round: number; at: number }

function pickIndex(random: () => number, count: number): number {
  const r = random()
  if (!Number.isFinite(r) || r <= 0) return 0
  if (r >= 1) return count - 1
  return Math.floor(r * count)
}

export function newJam(random: () => number): Jam {
  const tune: number[] = []
  const target = JAM_LENGTHS[JAM_LENGTHS.length - 1]
  while (tune.length < target) {
    if (tune.length === 0) {
      tune.push(pickIndex(random, PADS.length))
    } else {
      // Pick uniformly among the PADS.length - 1 pads other than the previous one.
      const prev = tune[tune.length - 1]
      const choice = pickIndex(random, PADS.length - 1)
      tune.push(choice >= prev ? choice + 1 : choice)
    }
  }
  return { tune, round: 0, at: 0 }
}

export const jamNotes = (jam: Jam) =>
  Number.isInteger(jam.round) && jam.round >= 0 && jam.round < JAM_LENGTHS.length
    ? jam.tune.slice(0, JAM_LENGTHS[jam.round])
    : []

export function pressPad(jam: Jam, pad: number): { jam: Jam; result: 'right' | 'wrong' | 'round' | 'won' } {
  const round = Number.isInteger(jam.round) && jam.round >= 0 && jam.round < JAM_LENGTHS.length ? jam.round : 0
  const len = JAM_LENGTHS[round]
  if (
    !Number.isInteger(pad)
    || pad < 0
    || pad >= PADS.length
    || !Number.isInteger(jam.at)
    || jam.at < 0
    || jam.at >= len
    || jam.at >= jam.tune.length
    || jam.tune[jam.at] !== pad
  ) {
    return { jam: { ...jam, round, at: 0 }, result: 'wrong' }
  }
  const at = jam.at + 1
  if (at < len) return { jam: { ...jam, round, at }, result: 'right' }
  if (round === JAM_LENGTHS.length - 1) return { jam: { ...jam, round, at }, result: 'won' }
  return { jam: { ...jam, round: round + 1, at: 0 }, result: 'round' }
}

// --- SHIP

export const PICKUP: [number, number] = [byId.ship.x + 2.6, byId.ship.z - 2.8]

/** Where a box can be wanted, and the spot on that terrace it goes. */
export const DROPS: { to: PlatformId; x: number; z: number }[] =
  (['plan', 'template', 'act', 'reflect', 'memory', 'play', 'grow', 'jam', 'dock'] as const).map((to) => {
    const [dx, dz] = to === 'grow' ? [2.6, -1] : to === 'jam' ? [-6, -5.6] : [2.7, 2.7]
    return { to, x: byId[to].x + dx, z: byId[to].z + dz }
  })

/** The next address: never the last one again. */
export function nextDrop(last: PlatformId | null, random: () => number) {
  const open = DROPS.filter((d) => d.to !== last)
  return open[pickIndex(random, open.length)]
}

// --- GROW

export type Bed = 'bare' | 'dry' | 'growing' | 'flower'
export const GROW_SECONDS = 7
export const BEDS: [number, number][] = PROPS.filter((p) => p.kind === 'plot').map((p) => [byId[p.on].x + p.x, byId[p.on].z + p.z])

/** What tending a bed does to it. Growing and flowering beds are left alone. */
export const tend = (bed: Bed): Bed => (bed === 'bare' ? 'dry' : bed === 'dry' ? 'growing' : bed)

// --- RUN: through every ring in order and back to the post.

export const RUN_PAR = 40
export const RUN_START: [number, number] = [byId.run.x + 1.4, byId.run.z + 1.4]
export const RINGS: [number, number][] = [
  [-39, -26], [-26, -26], [-13, -26], [0, -26], [0, -13], [0, -6], [-6, 0], [-13, 0], [-26, 0], [-39, 0], [-52, 0], [-52, -13], [-52, -25],
]
export const RING_REACH = 1.9

// --- PLAY

export const BALL_RADIUS = 0.45
export const PITCH = { x0: byId.play.x - 8, x1: byId.play.x + 8.9, z0: byId.play.z - 7, z1: byId.play.z + 7.4, line: byId.play.x + 8.1, half: 2.35 }
/** Clear of where the strollers turn round. */
export const BALL_START: [number, number] = [byId.play.x + 3, byId.play.z]

export interface Ball { x: number; z: number; vx: number; vz: number }

/** Rolls the ball: it slows, and comes back off the edges. True when it is over the line between the posts. */
export function roll(b: Ball, dt: number): boolean {
  if (
    !b
    || !Number.isFinite(dt)
    || dt <= 0
    || !Number.isFinite(b.x)
    || !Number.isFinite(b.z)
    || !Number.isFinite(b.vx)
    || !Number.isFinite(b.vz)
  ) {
    return false
  }
  const travel = Math.hypot(b.vx, b.vz) * dt
  const steps = Math.max(1, Math.min(256, Math.ceil(travel / 0.2)))
  const stepDt = dt / steps
  const drag = Math.exp(-0.85 * stepDt)
  for (let i = 0; i < steps; i++) {
    b.x += b.vx * stepDt
    b.z += b.vz * stepDt
    b.vx *= drag
    b.vz *= drag
    const mouth = Math.abs(b.z - byId.play.z) < PITCH.half - BALL_RADIUS
    if (mouth && b.x > PITCH.line) return true
    const x1 = mouth ? PITCH.x1 : PITCH.line - BALL_RADIUS
    if (b.x < PITCH.x0) { b.x = PITCH.x0; b.vx = Math.abs(b.vx) * 0.7 }
    if (b.x > x1) { b.x = x1; b.vx = -Math.abs(b.vx) * 0.7 }
    if (b.z < PITCH.z0) { b.z = PITCH.z0; b.vz = Math.abs(b.vz) * 0.7 }
    if (b.z > PITCH.z1) { b.z = PITCH.z1; b.vz = -Math.abs(b.vz) * 0.7 }
  }
  return false
}

/** Resting so close to an edge that nobody could get behind it without stepping off. */
export function stranded(b: Ball): boolean {
  if (!b || !Number.isFinite(b.x) || !Number.isFinite(b.z) || !Number.isFinite(b.vx) || !Number.isFinite(b.vz)) {
    return true
  }
  const near = 1.3
  return Math.hypot(b.vx, b.vz) < 0.4 && (b.x < PITCH.x0 + near || b.x > PITCH.line - near || b.z < PITCH.z0 + near || b.z > PITCH.z1 - near)
}

/** Knocks the ball away from a body it is touching. True if it did. */
export function kick(b: Ball, x: number, z: number, reach: number, power: number): boolean {
  if (
    !Number.isFinite(b.x)
    || !Number.isFinite(b.z)
    || !Number.isFinite(b.vx)
    || !Number.isFinite(b.vz)
    || !Number.isFinite(x)
    || !Number.isFinite(z)
    || !Number.isFinite(reach)
    || reach < 0
    || !Number.isFinite(power)
    || power < 0
  ) {
    return false
  }
  const dx = b.x - x
  const dz = b.z - z
  const dist = Math.hypot(dx, dz)
  if (dist > reach + BALL_RADIUS) return false
  const nx = dist > 0 ? dx / dist : 1
  const nz = dist > 0 ? dz / dist : 0
  b.x = x + nx * (reach + BALL_RADIUS)
  b.z = z + nz * (reach + BALL_RADIUS)
  const along = b.vx * nx + b.vz * nz
  const push = Math.max(0, power - along)
  b.vx += nx * push
  b.vz += nz * push
  return true
}

// --- REST

export const SEAT: [number, number] = [byId.nap.x - 0.9, byId.nap.z + 4.2]
export const COUNTER: [number, number] = [byId.swap.x + 3.4, byId.swap.z - 1.9]
export const JAM_POST: [number, number] = [byId.jam.x, byId.jam.z + 5.3]

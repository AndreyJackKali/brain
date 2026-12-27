/**
 * The map of my world, as plain data: stone terraces over a void. An inner
 * loop (template, plan, act, reflect) runs around the core, and past it are the
 * terraces where there is something to do. Everything that
 * decides where a body can stand lives here, so it can be tested without a GPU.
 *
 * x runs east, z runs south, y is up. Units are roughly half a Teeny.
 */

import { TOPICS } from './about'

export type PlatformId =
  | 'core' | 'template' | 'memory' | 'plan' | 'dock' | 'act' | 'pods' | 'reflect' | 'warden' | 'gate'
  | 'play' | 'swap' | 'grow' | 'run' | 'jam' | 'ship' | 'nap' | 'home' | 'studio' | 'omen' | 'shout'

export interface Platform {
  id: PlatformId
  sign: string
  x: number
  z: number
  /** The top of the floor. */
  y: number
  w: number
  d: number
  color: string
  walls: boolean
}

export const PLATFORMS: Platform[] = [
  { id: 'core', sign: '', x: 0, z: 0, y: 0, w: 17, d: 17, color: '#4cc9ff', walls: false },
  { id: 'template', sign: 'TEMPLATE', x: -26, z: 0, y: 0, w: 16, d: 16, color: '#3d8bff', walls: true },
  { id: 'memory', sign: 'MEMORY', x: -26, z: -26, y: 1.5, w: 13, d: 13, color: '#b06bff', walls: true },
  { id: 'plan', sign: 'PLAN', x: 0, z: -26, y: 2, w: 16, d: 16, color: '#b06bff', walls: true },
  { id: 'dock', sign: 'CHARGE', x: 26, z: -26, y: 1, w: 13, d: 13, color: '#ffd23d', walls: true },
  { id: 'act', sign: 'ACT', x: 26, z: 0, y: 0, w: 16, d: 16, color: '#ffa02e', walls: true },
  { id: 'pods', sign: 'SPARES', x: 26, z: 26, y: -1, w: 13, d: 13, color: '#ff4f7b', walls: true },
  { id: 'reflect', sign: 'REFLECT', x: 0, z: 26, y: -2, w: 16, d: 16, color: '#6fdc3c', walls: true },
  { id: 'warden', sign: 'WARDENS', x: -26, z: 26, y: -1, w: 13, d: 13, color: '#ff4f3d', walls: true },
  { id: 'gate', sign: '', x: 0, z: -49, y: 3, w: 14, d: 12, color: '#e9f6ff', walls: true },
  { id: 'play', sign: 'PLAY', x: 52, z: 0, y: 1, w: 18, d: 16, color: '#ff6fb1', walls: true },
  { id: 'swap', sign: 'SWAP', x: 52, z: -26, y: 2, w: 13, d: 13, color: '#2fe0c8', walls: true },
  { id: 'grow', sign: 'GROW', x: -52, z: 0, y: 1, w: 16, d: 16, color: '#8be04a', walls: true },
  { id: 'run', sign: 'RUN', x: -52, z: -26, y: 2.5, w: 13, d: 13, color: '#ff7a3d', walls: true },
  { id: 'jam', sign: 'JAM', x: 0, z: 52, y: -1, w: 16, d: 16, color: '#7a7dff', walls: true },
  { id: 'ship', sign: 'SHIP', x: 26, z: 52, y: 0, w: 13, d: 13, color: '#ffc04a', walls: true },
  { id: 'nap', sign: 'REST', x: -26, z: 52, y: 0, w: 13, d: 13, color: '#ff8a4a', walls: true },
  { id: 'home', sign: "TEENY'S HOUSE", x: -52, z: 26, y: 0, w: 22, d: 22, color: '#ffb45a', walls: true },
  { id: 'studio', sign: 'STUDIO', x: 52, z: 26, y: 0, w: 14, d: 14, color: '#5ad1c0', walls: true },
  { id: 'omen', sign: 'OMENS', x: 52, z: 52, y: 1, w: 13, d: 13, color: '#c07aff', walls: true },
  { id: 'shout', sign: 'SHOUT', x: -52, z: 52, y: 1, w: 14, d: 14, color: '#3fb6ff', walls: true },
]

for (const p of PLATFORMS) Object.freeze(p)
Object.freeze(PLATFORMS)

export const byId = Object.freeze(
  Object.assign(
    Object.create(null) as Record<PlatformId, Platform>,
    Object.fromEntries(PLATFORMS.map((p) => [p.id, p])),
  ),
)

/** The loop, in the order the arrows run. */
export const LOOP: PlatformId[] = ['template', 'memory', 'plan', 'dock', 'act', 'pods', 'reflect', 'warden']

export const LINKS: [PlatformId, PlatformId][] = [
  ...LOOP.map((id, i): [PlatformId, PlatformId] => [id, LOOP[(i + 1) % LOOP.length]]),
  ['core', 'template'], ['core', 'plan'], ['core', 'act'], ['core', 'reflect'],
  ['plan', 'gate'],
  ['act', 'play'], ['dock', 'swap'], ['swap', 'play'],
  ['template', 'grow'], ['memory', 'run'], ['run', 'grow'],
  ['reflect', 'jam'], ['pods', 'ship'], ['jam', 'ship'], ['warden', 'nap'], ['nap', 'jam'],
  ['grow', 'home'], ['warden', 'home'],
  ['pods', 'studio'], ['play', 'studio'], ['studio', 'omen'], ['ship', 'omen'],
  ['home', 'shout'], ['nap', 'shout'],
]

/** Where the wardens go. Past the loop they lose interest. */
export const PATROLLED: PlatformId[] = [...LOOP, 'core', 'gate']

export const BRIDGE_WIDTH = 4

export interface Bridge {
  a: PlatformId
  b: PlatformId
  /** Which way it runs. Both ends share the other coordinate. */
  axis: 'x' | 'z'
  /** Start and end along the axis, start < end. */
  from: number
  to: number
  /** The shared coordinate. */
  at: number
  y0: number
  y1: number
}

export const BRIDGES: Bridge[] = LINKS.map(([a, b]) => {
  const p = byId[a]
  const q = byId[b]
  const axis = p.z === q.z ? 'x' : 'z'
  const size = axis === 'x' ? 'w' : 'd'
  const [lo, hi] = p[axis] < q[axis] ? [p, q] : [q, p]
  return {
    a, b, axis,
    from: lo[axis] + lo[size] / 2,
    to: hi[axis] - hi[size] / 2,
    at: axis === 'x' ? p.z : p.x,
    y0: lo.y,
    y1: hi.y,
  }
})

const clamp01 = (t: number) => Math.min(1, Math.max(0, t))

/**
 * The floor height under a point, or null over the void. `pad` keeps a body's
 * centre that far in from every edge.
 */
export function groundAt(x: number, z: number, pad = 0): number | null {
  if (!Number.isFinite(x) || !Number.isFinite(z) || !Number.isFinite(pad) || pad < 0) return null
  for (const b of BRIDGES) {
    const along = b.axis === 'x' ? x : z
    const across = b.axis === 'x' ? z : x
    if (along >= b.from && along <= b.to && Math.abs(across - b.at) <= BRIDGE_WIDTH / 2 - pad) {
      return b.y0 + (b.y1 - b.y0) * clamp01((along - b.from) / (b.to - b.from))
    }
    // The mouth of a bridge, where the platform's own edge padding would stop a body.
    const mouth = Math.abs(across - b.at) <= BRIDGE_WIDTH / 2 - pad
    if (mouth && along > b.from - pad && along < b.from) return b.y0
    if (mouth && along < b.to + pad && along > b.to) return b.y1
  }
  for (const p of PLATFORMS) {
    if (Math.abs(x - p.x) <= p.w / 2 - pad && Math.abs(z - p.z) <= p.d / 2 - pad) return p.y
  }
  return null
}

export function platformAt(x: number, z: number): Platform | null {
  if (!Number.isFinite(x) || !Number.isFinite(z)) return null
  return PLATFORMS.find((p) => Math.abs(x - p.x) <= p.w / 2 && Math.abs(z - p.z) <= p.d / 2) ?? null
}

/** The platforms to walk through to get from one to another. The core is never a shortcut: its shaft is in the way. */
export function route(from: PlatformId, to: PlatformId): PlatformId[] {
  if (!Object.hasOwn(byId, from) || !Object.hasOwn(byId, to)) return []
  const queue: PlatformId[][] = [[from]]
  const seen = new Set<PlatformId>([from])
  while (queue.length) {
    const path = queue.shift()!
    const last = path[path.length - 1]
    if (last === to) return path
    if (last === 'core' && last !== from) continue
    for (const [a, b] of LINKS) {
      const next = a === last ? b : b === last ? a : null
      if (next && !seen.has(next)) {
        seen.add(next)
        queue.push([...path, next])
      }
    }
  }
  return []
}

export type PropKind = 'desk' | 'crates' | 'shelf' | 'plant' | 'rack' | 'pod' | 'lantern' | 'charger' | 'table' | 'barrel'
  | 'bed' | 'nightstand' | 'rail' | 'basket' | 'bowl' | 'sofa' | 'tub' | 'toilet' | 'sink' | 'workdesk' | 'drafting' | 'model' | 'basin' | 'cushion'
  | 'stall' | 'plot' | 'goal' | 'bench' | 'fire' | 'tree' | 'speaker' | 'post' | 'stand' | 'mast' | 'kiosk'

/** Footprints, width by depth, before turning. */
export const FOOTPRINT: Record<PropKind, [number, number]> = {
  desk: [2.6, 1.2], crates: [2, 1.8], shelf: [2.4, 0.8], plant: [0.8, 0.8], rack: [1.1, 1],
  pod: [1.7, 1.7], lantern: [0.5, 0.5], charger: [1.4, 1.2], table: [2.4, 1.4], barrel: [0.9, 0.9],
  bed: [2.8, 3.7], nightstand: [0.9, 0.9], rail: [2.8, 0.9], basket: [1.7, 1.5], bowl: [0.6, 0.6], sofa: [3.6, 1.3],
  tub: [3.4, 1.7], toilet: [1, 1.3], sink: [1.4, 0.8], workdesk: [3.8, 1.4], drafting: [2.6, 1.6], model: [3, 3], basin: [2.2, 2.2], cushion: [1.1, 1.1],
  stall: [4, 1.6], plot: [1.9, 1.9], goal: [0.6, 5.4], bench: [2.2, 0.8], fire: [1.5, 1.5], tree: [1.2, 1.2], speaker: [1.3, 1.1], post: [0.7, 0.7],
  stand: [0.7, 0.7], mast: [1.8, 1.8], kiosk: [1.7, 0.9],
}

export interface Prop {
  kind: PropKind
  on: PlatformId
  /** Offset from the platform's centre. */
  x: number
  z: number
  /** Quarter turns. */
  turn?: 0 | 1 | 2 | 3
}

export const PROPS: Prop[] = [
  { on: 'template', kind: 'crates', x: -6.2, z: -4, turn: 1 },
  { on: 'template', kind: 'desk', x: 4.8, z: -5.4 },
  { on: 'template', kind: 'plant', x: 7, z: -7 },
  { on: 'template', kind: 'rack', x: -6.9, z: 4 },
  { on: 'template', kind: 'rack', x: -6.9, z: 5.2 },
  { on: 'template', kind: 'crates', x: 5.6, z: 5.8 },
  { on: 'template', kind: 'lantern', x: 7.2, z: 3 },
  { on: 'template', kind: 'table', x: -3.8, z: 6 },
  { on: 'memory', kind: 'shelf', x: -4.2, z: -5.4 },
  { on: 'memory', kind: 'shelf', x: 4.2, z: -5.4 },
  { on: 'memory', kind: 'shelf', x: -5.4, z: 4.2, turn: 1 },
  { on: 'memory', kind: 'table', x: 4, z: 4 },
  { on: 'memory', kind: 'lantern', x: 5.7, z: -3.2 },
  { on: 'plan', kind: 'table', x: 4.8, z: -4.6 },
  { on: 'plan', kind: 'desk', x: -5.2, z: -5.2 },
  { on: 'plan', kind: 'plant', x: -7, z: -6.9 },
  { on: 'plan', kind: 'shelf', x: -7, z: 4.6, turn: 1 },
  { on: 'plan', kind: 'crates', x: 5.8, z: 5.6, turn: 1 },
  { on: 'plan', kind: 'lantern', x: 7.2, z: -3 },
  { on: 'plan', kind: 'barrel', x: -4.4, z: 6.8 },
  { on: 'dock', kind: 'charger', x: -4, z: -5 },
  { on: 'dock', kind: 'charger', x: 4, z: -5 },
  { on: 'dock', kind: 'rack', x: -5.3, z: 3.4 },
  { on: 'dock', kind: 'rack', x: -5.3, z: 4.6 },
  { on: 'dock', kind: 'barrel', x: 4.8, z: 4.6 },
  { on: 'act', kind: 'desk', x: 5, z: -5.2 },
  { on: 'act', kind: 'crates', x: -6, z: -5.8 },
  { on: 'act', kind: 'crates', x: -6.4, z: 5, turn: 1 },
  { on: 'act', kind: 'crates', x: 5.8, z: 6 },
  { on: 'act', kind: 'barrel', x: 7, z: 3.4 },
  { on: 'act', kind: 'rack', x: 7, z: -6.9 },
  { on: 'act', kind: 'lantern', x: -3.2, z: 7.2 },
  { on: 'pods', kind: 'pod', x: -4.4, z: -4.6 },
  { on: 'pods', kind: 'pod', x: 3.4, z: -4.6 },
  { on: 'pods', kind: 'pod', x: 5.4, z: -4.6 },
  { on: 'pods', kind: 'pod', x: -4.8, z: 4 },
  { on: 'pods', kind: 'rack', x: 5.2, z: 4.8 },
  { on: 'reflect', kind: 'desk', x: 4.6, z: -5 },
  { on: 'reflect', kind: 'plant', x: 7, z: -6.8 },
  { on: 'reflect', kind: 'table', x: 5, z: 5.2 },
  { on: 'reflect', kind: 'shelf', x: -7, z: -4.8, turn: 1 },
  { on: 'reflect', kind: 'crates', x: -6, z: 6 },
  { on: 'reflect', kind: 'lantern', x: 7.2, z: 3 },
  { on: 'reflect', kind: 'plant', x: -3.4, z: -7 },
  { on: 'warden', kind: 'desk', x: 4.2, z: -4.8 },
  { on: 'warden', kind: 'rack', x: -4.6, z: -5.3 },
  { on: 'warden', kind: 'rack', x: -3.4, z: -5.3 },
  { on: 'warden', kind: 'lantern', x: 5.6, z: 5.6 },
  { on: 'gate', kind: 'lantern', x: -4.6, z: -3.4 },
  { on: 'gate', kind: 'lantern', x: 4.6, z: -3.4 },
  { on: 'gate', kind: 'crates', x: -5.4, z: 3.8 },
  { on: 'play', kind: 'goal', x: 8.6, z: 0 },
  { on: 'play', kind: 'bench', x: -5.6, z: 7 },
  { on: 'play', kind: 'lantern', x: -7.8, z: 6.8 },
  { on: 'play', kind: 'lantern', x: 7.8, z: -6.6 },
  { on: 'swap', kind: 'stall', x: 3.6, z: -3.6 },
  { on: 'swap', kind: 'crates', x: -4.8, z: -4.8 },
  { on: 'swap', kind: 'shelf', x: 5.6, z: 3.6, turn: 1 },
  { on: 'swap', kind: 'lantern', x: -4.8, z: 5.6 },
  { on: 'swap', kind: 'plant', x: 5.4, z: 5.6 },
  { on: 'grow', kind: 'plot', x: -4.6, z: -4.4 },
  { on: 'grow', kind: 'plot', x: 4.4, z: -4.4 },
  { on: 'grow', kind: 'plot', x: -4.6, z: 0.2 },
  { on: 'grow', kind: 'plot', x: -4.6, z: 4.8 },
  { on: 'grow', kind: 'plot', x: 2.7, z: 4.8 },
  { on: 'grow', kind: 'plot', x: 4.9, z: 4.8 },
  { on: 'grow', kind: 'tree', x: 7, z: -6.6 },
  { on: 'grow', kind: 'tree', x: -7, z: 7 },
  { on: 'grow', kind: 'tree', x: 7, z: 7 },
  { on: 'grow', kind: 'barrel', x: 7, z: 2.8 },
  { on: 'run', kind: 'post', x: 2.8, z: 2.8 },
  { on: 'run', kind: 'bench', x: -4, z: -4.8 },
  { on: 'run', kind: 'tree', x: 5.4, z: 5.4 },
  { on: 'run', kind: 'lantern', x: -5.4, z: 5.4 },
  { on: 'jam', kind: 'post', x: 0, z: 6.4 },
  { on: 'jam', kind: 'speaker', x: -6.4, z: 6.6 },
  { on: 'jam', kind: 'speaker', x: 6.4, z: 6.6 },
  { on: 'jam', kind: 'speaker', x: 6.6, z: -6.2 },
  { on: 'ship', kind: 'crates', x: 4.6, z: -4.6 },
  { on: 'ship', kind: 'crates', x: 4.6, z: 4.4, turn: 1 },
  { on: 'ship', kind: 'crates', x: 1.8, z: 5.2 },
  { on: 'ship', kind: 'desk', x: -4, z: 4.8, turn: 2 },
  { on: 'ship', kind: 'lantern', x: -5.6, z: -3 },
  { on: 'nap', kind: 'fire', x: -2.8, z: 2.8 },
  { on: 'nap', kind: 'bench', x: -2.8, z: 5.5, turn: 2 },
  { on: 'nap', kind: 'bench', x: -5.4, z: 2.9, turn: 1 },
  { on: 'nap', kind: 'tree', x: 5.2, z: 5.2 },
  { on: 'nap', kind: 'tree', x: -5.2, z: -4.8 },
  { on: 'nap', kind: 'barrel', x: 5.4, z: -4.8 },
  { on: 'home', kind: 'bed', x: -8.2, z: -8.1 },
  { on: 'home', kind: 'nightstand', x: -5.9, z: -9.5 },
  { on: 'home', kind: 'rail', x: -9.5, z: -2.9, turn: 1 },
  { on: 'home', kind: 'workdesk', x: 6.9, z: -9.2 },
  { on: 'home', kind: 'shelf', x: 10.4, z: -6.4, turn: 3 },
  { on: 'home', kind: 'rack', x: 4.1, z: -9.5 },
  { on: 'home', kind: 'tub', x: -9.2, z: 4.2, turn: 1 },
  { on: 'home', kind: 'toilet', x: -9.3, z: 8, turn: 1 },
  { on: 'home', kind: 'sink', x: -5.8, z: 1.6 },
  { on: 'home', kind: 'sofa', x: -2.4, z: 8.6, turn: 1 },
  { on: 'home', kind: 'table', x: 2.5, z: 8.6, turn: 1 },
  { on: 'home', kind: 'basket', x: 7.4, z: 8.4 },
  { on: 'home', kind: 'bowl', x: 9.6, z: 6.4 },
  { on: 'home', kind: 'plant', x: 10.3, z: 3.4 },
  { on: 'home', kind: 'lantern', x: 10.3, z: 10.2 },
  { on: 'studio', kind: 'drafting', x: 3.8, z: -4.6 },
  { on: 'studio', kind: 'model', x: 3.8, z: 3.9 },
  { on: 'studio', kind: 'shelf', x: -4.4, z: -5.6 },
  { on: 'studio', kind: 'crates', x: -5, z: 5 },
  { on: 'studio', kind: 'lantern', x: 6.4, z: -2.4 },
  { on: 'omen', kind: 'basin', x: 2.9, z: 2.9 },
  { on: 'omen', kind: 'cushion', x: 0.4, z: 4.4 },
  { on: 'omen', kind: 'cushion', x: 4.8, z: 0.4 },
  { on: 'omen', kind: 'tree', x: 5.2, z: -4.8 },
  { on: 'omen', kind: 'lantern', x: -5.4, z: -3.4 },
  { on: 'shout', kind: 'kiosk', x: -3.9, z: -4.7 },
  { on: 'shout', kind: 'kiosk', x: 3.4, z: -4.7 },
  { on: 'shout', kind: 'kiosk', x: -5.7, z: 3.2, turn: 1 },
  { on: 'shout', kind: 'kiosk', x: 3.9, z: 3 },
  { on: 'shout', kind: 'mast', x: -5.8, z: -0.9 },
  { on: 'shout', kind: 'speaker', x: -4, z: 6 },
  { on: 'shout', kind: 'lantern', x: 6.4, z: -5.8 },
  // Under every question mark.
  ...TOPICS.map((t) => ({ on: t.on, kind: 'stand' as const, x: t.x, z: t.z })),
]

/** Walls inside a house: a tall one shuts a way through, a low one lets you see into the next room. */
export const PARTITIONS: { on: PlatformId; x: number; z: number; w: number; d: number; rows: number }[] = [
  { on: 'home', x: -10.55, z: 0, w: 0.9, d: 5, rows: 8 },
  // The bedroom, over the bathroom.
  { on: 'home', x: -2.8, z: -7.9, w: 0.6, d: 4.4, rows: 3 },
  { on: 'home', x: -6.8, z: 0.6, w: 6.6, d: 0.6, rows: 3 },
  // The bathroom, from the front room.
  { on: 'home', x: -3.3, z: 1.6, w: 0.6, d: 2.6, rows: 3 },
  { on: 'home', x: -3.3, z: 8.6, w: 0.6, d: 4, rows: 3 },
  // The office.
  { on: 'home', x: 2.8, z: -8.2, w: 0.6, d: 3.8, rows: 3 },
  { on: 'home', x: 8.4, z: -3, w: 4.6, d: 0.6, rows: 3 },
]

/** What a foot goes into, not round. */
const SOFT: PropKind[] = ['basket', 'bowl', 'cushion']

export const SHAFT_RADIUS = 3.1

interface Block { x: number; z: number; hw: number; hd: number }

const WALL = 0.9

/** Everything solid, as boxes on the floor plan. */
export const BLOCKS: Block[] = [
  ...PARTITIONS.map((p) => ({ x: byId[p.on].x + p.x, z: byId[p.on].z + p.z, hw: p.w / 2, hd: p.d / 2 })),
  ...PROPS.filter((p) => !SOFT.includes(p.kind)).map((p) => {
    const [w, d] = FOOTPRINT[p.kind]
    const turned = (p.turn ?? 0) % 2 === 1
    return { x: byId[p.on].x + p.x, z: byId[p.on].z + p.z, hw: (turned ? d : w) / 2, hd: (turned ? w : d) / 2 }
  }),
  // The north and west walls, each split by the way through.
  ...PLATFORMS.filter((p) => p.walls).flatMap((p) => {
    const nLen = (p.w - 5) / 2
    const wLen = (p.d - 5) / 2
    return [-1, 1].flatMap((s) => [
      { x: p.x + s * (2.5 + nLen / 2), z: p.z - p.d / 2 + WALL / 2, hw: nLen / 2, hd: WALL / 2 },
      { x: p.x - p.w / 2 + WALL / 2, z: p.z + s * (2.5 + wLen / 2), hw: WALL / 2, hd: wLen / 2 },
    ])
  }),
]

for (const b of BRIDGES) Object.freeze(b)
Object.freeze(BRIDGES)
for (const blk of BLOCKS) Object.freeze(blk)
Object.freeze(BLOCKS)

/** Whether a body of this radius can stand here. */
export function canStand(x: number, z: number, radius = 0.5, gateOpen = false): boolean {
  if (!Number.isFinite(x) || !Number.isFinite(z) || !Number.isFinite(radius) || radius < 0) return false
  if (groundAt(x, z, radius * 0.6) === null) return false
  if (Math.hypot(x, z) < SHAFT_RADIUS + radius) return false
  if (!gateOpen && z < byId.gate.z - byId.gate.d / 2 + 1.2 + radius) return false
  return !BLOCKS.some((b) => {
    if (Math.abs(x - b.x) <= b.hw && Math.abs(z - b.z) <= b.hd) return true
    const dx = Math.max(0, Math.abs(x - b.x) - b.hw)
    const dz = Math.max(0, Math.abs(z - b.z) - b.hd)
    return dx * dx + dz * dz < radius * radius
  })
}

const safeLane = (lane: number) =>
  Number.isFinite(lane) ? Math.min(BRIDGE_WIDTH / 2 - 0.25, Math.max(0, lane)) : 0.95

/** Moves a body, sliding along whatever stops it without tunneling through thin partitions. */
export function slide(x: number, z: number, dx: number, dz: number, radius = 0.5, gateOpen = false): [number, number] {
  if (!Number.isFinite(x) || !Number.isFinite(z)) return [0, 0]
  if (!Number.isFinite(dx) || !Number.isFinite(dz) || !Number.isFinite(radius) || radius < 0) return [x, z]
  const dist = Math.hypot(dx, dz)
  if (dist === 0) return [x, z]
  const maxStep = Math.max(0.15, Math.min(0.4, radius > 0 ? radius * 0.75 : 0.25))
  const steps = Math.max(1, Math.min(256, Math.ceil(dist / maxStep)))
  const sx = dx / steps
  const sz = dz / steps
  let cx = x
  let cz = z
  for (let i = 0; i < steps; i++) {
    if (canStand(cx + sx, cz + sz, radius, gateOpen)) {
      cx += sx
      cz += sz
    } else {
      let moved = false
      if (sx && canStand(cx + sx, cz, radius, gateOpen)) {
        cx += sx
        moved = true
      }
      if (sz && canStand(cx, cz + sz, radius, gateOpen)) {
        cz += sz
        moved = true
      }
      if (!moved) break
    }
  }
  return [cx, cz]
}

/** The corners a hauler walks, keeping to the right of each bridge. */
export function haulLoop(reverse: boolean, lane = 0.95): [number, number][] {
  const offset = safeLane(lane)
  const ids = reverse ? [...LOOP].reverse() : LOOP
  const dir = (a: Platform, b: Platform): [number, number] => [Math.sign(b.x - a.x), Math.sign(b.z - a.z)]
  return ids.map((id, i) => {
    const here = byId[id]
    const [ix, iz] = dir(byId[ids[(i + ids.length - 1) % ids.length]], here)
    const [ox, oz] = dir(here, byId[ids[(i + 1) % ids.length]])
    const straight = ix === ox && iz === oz
    const rx = straight ? -iz : -iz - oz
    const rz = straight ? ix : ix + ox
    return [here.x + rx * offset, here.z + rz * offset]
  })
}

/** Two terraces and back, for the ones out for a stroll. */
export function strollLoop(a: PlatformId, b: PlatformId, lane = 0.95): [number, number][] {
  if (!Object.hasOwn(byId, a) || !Object.hasOwn(byId, b)) return []
  const offset = safeLane(lane)
  const p = byId[a]
  const q = byId[b]
  if (a === b) {
    return [
      [p.x - offset, p.z - offset], [p.x + offset, p.z - offset],
      [p.x + offset, p.z + offset], [p.x - offset, p.z + offset],
    ]
  }
  const dx = Math.sign(q.x - p.x)
  const dz = Math.sign(q.z - p.z)
  return [
    [p.x - dz * offset, p.z + dx * offset], [q.x - dz * offset, q.z + dx * offset],
    [q.x + dz * offset, q.z - dx * offset], [p.x + dz * offset, p.z - dx * offset],
  ]
}

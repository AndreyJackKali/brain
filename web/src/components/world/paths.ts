/** Finding a way on foot round my world: over the bridges, round the furniture and through the doors. */

import { canStand } from './layout'

const CELL = 0.5
const REACH = 160
const SIZE = REACH * 2 + 1
const WIDE = 0.46
const MAX_COORD = (REACH + 3) * CELL

const normZero = (v: number) => (v === 0 ? 0 : v)
const inRange = (x: number, z: number) =>
  typeof x === 'number' && typeof z === 'number' && Number.isFinite(x) && Number.isFinite(z) && Math.abs(x) <= MAX_COORD && Math.abs(z) <= MAX_COORD

/** 0 not looked at yet, 1 clear, 2 not. Filled in as it is needed. */
const known = new Uint8Array(SIZE * SIZE)
const clear = (i: number, k: number) => {
  if (!Number.isInteger(i) || !Number.isInteger(k) || Math.abs(i) > REACH || Math.abs(k) > REACH) return false
  const at = (k + REACH) * SIZE + i + REACH
  if (!known[at]) known[at] = canStand(i * CELL, k * CELL, WIDE) ? 1 : 2
  return known[at] === 1
}

const straight = (ax: number, az: number, bx: number, bz: number) => {
  if (!Number.isFinite(ax) || !Number.isFinite(az) || !Number.isFinite(bx) || !Number.isFinite(bz)) return false
  const d = Math.hypot(bx - ax, bz - az)
  const steps = Math.ceil(d / 0.2)
  for (let s = 0; s <= steps; s++) {
    const t = steps ? s / steps : 0
    if (!canStand(ax + (bx - ax) * t, az + (bz - az) * t, WIDE)) return false
  }
  return true
}

/** The nearest clear cell to a point. */
function snap(x: number, z: number, requireSightForStandable = false): [number, number] | null {
  if (!inRange(x, z)) return null
  const ci = Math.round(x / CELL)
  const ck = Math.round(z / CELL)
  const standable = canStand(x, z, WIDE)
  let bestSight: [number, number] | null = null
  let nearSight = Infinity
  let bestAny: [number, number] | null = null
  let nearAny = Infinity
  for (let i = ci - 3; i <= ci + 3; i++) for (let k = ck - 3; k <= ck + 3; k++) {
    if (!clear(i, k)) continue
    const gx = i * CELL
    const gz = k * CELL
    const d = Math.hypot(gx - x, gz - z)
    if (d < nearAny) { nearAny = d; bestAny = [i, k] }
    if (standable && d < nearSight && straight(gx, gz, x, z)) { nearSight = d; bestSight = [i, k] }
  }
  if (standable && requireSightForStandable) return bestSight
  return bestSight ?? bestAny
}

const STEPS = [[1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1], [1, 1, Math.SQRT2], [1, -1, Math.SQRT2], [-1, 1, Math.SQRT2], [-1, -1, Math.SQRT2]] as const

/** The corners to walk to get from one point to another, the last being the end itself. Empty when there is no way. */
export function findPath(from: readonly [number, number], to: readonly [number, number]): [number, number][] {
  if (!Array.isArray(from) || !Array.isArray(to) || from.length < 2 || to.length < 2) return []
  if (!inRange(from[0], from[1]) || !inRange(to[0], to[1])) return []
  if (canStand(from[0], from[1], WIDE) && canStand(to[0], to[1], WIDE) && straight(from[0], from[1], to[0], to[1])) {
    return [[normZero(to[0]), normZero(to[1])]]
  }
  const a = snap(from[0], from[1], true)
  const b = snap(to[0], to[1], false)
  if (!a || !b) return []
  const id = (i: number, k: number) => (k + REACH) * SIZE + i + REACH
  const goal = id(b[0], b[1])
  const cost = new Map<number, number>([[id(a[0], a[1]), 0]])
  const came = new Map<number, number>()
  const shut = new Set<number>()
  const heap: [number, number][] = [[0, id(a[0], a[1])]]
  const push = (f: number, n: number) => {
    let c = heap.push([f, n]) - 1
    while (c > 0) {
      const p = (c - 1) >> 1
      if (heap[p][0] <= heap[c][0]) break
      ;[heap[p], heap[c]] = [heap[c], heap[p]]
      c = p
    }
  }
  const pop = () => {
    const top = heap[0]
    const last = heap.pop()!
    if (heap.length) {
      heap[0] = last
      for (let c = 0; ;) {
        const l = c * 2 + 1
        const r = l + 1
        let m = c
        if (l < heap.length && heap[l][0] < heap[m][0]) m = l
        if (r < heap.length && heap[r][0] < heap[m][0]) m = r
        if (m === c) break
        ;[heap[m], heap[c]] = [heap[c], heap[m]]
        c = m
      }
    }
    return top
  }
  while (heap.length) {
    const [, n] = pop()
    if (n === goal) break
    if (shut.has(n)) continue
    shut.add(n)
    const i = (n % SIZE) - REACH
    const k = Math.floor(n / SIZE) - REACH
    for (const [di, dk, len] of STEPS) {
      // Corners aren't cut: both sides of a diagonal have to be clear.
      if (!clear(i + di, k + dk) || (di && dk && (!clear(i + di, k) || !clear(i, k + dk)))) continue
      const m = id(i + di, k + dk)
      const g = cost.get(n)! + len
      if (g >= (cost.get(m) ?? Infinity)) continue
      cost.set(m, g)
      came.set(m, n)
      push(g + Math.hypot(b[0] - i - di, b[1] - k - dk), m)
    }
  }
  if (goal !== id(a[0], a[1]) && !came.has(goal)) return []
  const cells: [number, number][] = []
  if (
    canStand(to[0], to[1], WIDE)
    && (to[0] !== b[0] * CELL || to[1] !== b[1] * CELL)
    && straight(b[0] * CELL, b[1] * CELL, to[0], to[1])
  ) {
    cells.push([normZero(to[0]), normZero(to[1])])
  }
  for (let n: number | undefined = goal; n !== undefined; n = came.get(n)) {
    cells.push([normZero(((n % SIZE) - REACH) * CELL), normZero((Math.floor(n / SIZE) - REACH) * CELL)])
  }
  cells.reverse()
  // Pull it tight: from each corner, go straight to the furthest point in sight.
  const out: [number, number][] = []
  let [hx, hz] = from
  for (let c = 0; c < cells.length;) {
    let far = c
    for (let n = cells.length - 1; n > c; n--) if (straight(hx, hz, cells[n][0], cells[n][1])) { far = n; break }
    out.push([normZero(cells[far][0]), normZero(cells[far][1])])
    ;[hx, hz] = cells[far]
    c = far + 1
  }
  return out
}

import type { PlatformId } from './layout'
import {
  CAST_THOUGHTS,
  FIXTURES,
  NEEDED,
  TEARS,
  WARDENS_WAKE,
  awake,
  gateOpen,
  hunted,
  type CastId,
  type Fixture,
  type Tear,
} from './story'

export interface StoryProgressSummary {
  readonly foundIds: readonly string[]
  readonly remainingIds: readonly string[]
  readonly nextTearPlatform: PlatformId | null
  readonly awakeRatio: number
  readonly wardensAlerted: boolean
  readonly frontGateOpen: boolean
}

const FORBIDDEN_KEYS = new Set(['__proto__', 'constructor', 'prototype', 'toString', 'valueOf'])

const TEAR_BY_ID: Readonly<Record<string, Readonly<Tear>>> = (() => {
  const table = Object.create(null) as Record<string, Readonly<Tear>>
  for (const tear of TEARS) {
    table[tear.id] = Object.freeze({ ...tear })
  }
  return Object.freeze(table)
})()

const CAST_LOOKUP: Readonly<Record<string, readonly string[]>> = (() => {
  const table = Object.create(null) as Record<string, readonly string[]>
  for (const [id, lines] of Object.entries(CAST_THOUGHTS) as [CastId, string[]][]) {
    table[id] = Object.freeze([...lines])
  }
  return Object.freeze(table)
})()

export function lookupTearById(rawId: unknown): Readonly<Tear> | undefined {
  if (typeof rawId !== 'string') return undefined
  const key = rawId.trim().toLowerCase()
  if (!key || FORBIDDEN_KEYS.has(key) || !Object.hasOwn(TEAR_BY_ID, key)) return undefined
  return TEAR_BY_ID[key]
}

export function summarizeStoryProgress(foundRaw: unknown): StoryProgressSummary {
  const foundSet = new Set<string>()
  const orderedFound: string[] = []
  if (Array.isArray(foundRaw)) {
    for (const item of foundRaw) {
      if (typeof item !== 'string') continue
      const key = item.trim().toLowerCase()
      if (Object.hasOwn(TEAR_BY_ID, key) && !foundSet.has(key)) {
        foundSet.add(key)
        orderedFound.push(key)
      }
    }
  }
  const remaining = TEARS.filter((t) => !foundSet.has(t.id)).map((t) => t.id)
  const nextTear = TEARS.find((t) => !foundSet.has(t.id)) ?? null
  const progress = { found: orderedFound }
  return Object.freeze({
    foundIds: Object.freeze(orderedFound),
    remainingIds: Object.freeze(remaining),
    nextTearPlatform: nextTear ? nextTear.on : null,
    awakeRatio: awake(progress),
    wardensAlerted: hunted(progress),
    frontGateOpen: gateOpen(progress),
  })
}

export function selectCastThoughts(rawCast: unknown): readonly string[] | undefined {
  if (typeof rawCast !== 'string') return undefined
  const key = rawCast.trim().toLowerCase()
  if (!key || FORBIDDEN_KEYS.has(key) || !Object.hasOwn(CAST_LOOKUP, key)) return undefined
  return CAST_LOOKUP[key]
}

export function findNearestHomeFixture(x: unknown, z: unknown): Readonly<Fixture> | null {
  if (typeof x !== 'number' || typeof z !== 'number' || !Number.isFinite(x) || !Number.isFinite(z)) {
    return null
  }
  let best: Fixture | null = null
  let bestDist = Infinity
  for (const fixture of FIXTURES) {
    const dist = Math.hypot(x - fixture.x, z - fixture.z)
    if (dist <= fixture.reach && dist < bestDist) {
      best = fixture
      bestDist = dist
    }
  }
  return best ? Object.freeze({ ...best, lines: [...best.lines] }) : null
}

export { NEEDED, WARDENS_WAKE }

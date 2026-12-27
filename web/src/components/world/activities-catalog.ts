import { HATS, TODO, type HatId, type Purse, type TodoId } from "./activities"

type TodoItem = (typeof TODO)[number]
type HatItem = (typeof HATS)[number]

const TODO_IDS = Object.freeze(TODO.map((item) => item.id) as readonly TodoId[])
const HAT_IDS = Object.freeze(HATS.map((hat) => hat.id) as readonly HatId[])

const TODO_LOOKUP: Record<string, TodoId> = Object.assign(
  Object.create(null) as Record<string, TodoId>,
  Object.fromEntries(TODO_IDS.map((id) => [id, id]))
)

const HAT_LOOKUP: Record<string, HatId> = Object.assign(
  Object.create(null) as Record<string, HatId>,
  Object.fromEntries(HAT_IDS.map((id) => [id, id]))
)

const TODO_REGISTRY: Readonly<Record<TodoId, Readonly<TodoItem>>> = Object.freeze(
  Object.assign(
    Object.create(null) as Record<TodoId, Readonly<TodoItem>>,
    Object.fromEntries(TODO.map((item) => [item.id, Object.freeze({ ...item })]))
  )
)

const HAT_REGISTRY: Readonly<Record<HatId, Readonly<HatItem>>> = Object.freeze(
  Object.assign(
    Object.create(null) as Record<HatId, Readonly<HatItem>>,
    Object.fromEntries(HATS.map((hat) => [hat.id, Object.freeze({ ...hat })]))
  )
)

const TOTAL_WARDROBE_COST = HATS.reduce((acc, hat) => acc + hat.cost, 0)

function hasUnsafeControlOrFormatChar(value: string): boolean {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i)
    if (
      code <= 0x1f ||
      (code >= 0x7f && code <= 0x9f) ||
      (code >= 0x200b && code <= 0x200f) ||
      (code >= 0x202a && code <= 0x202e) ||
      (code >= 0x2060 && code <= 0x2069) ||
      code === 0xfeff ||
      (code >= 0xd800 && code <= 0xdfff)
    ) {
      return true
    }
  }
  return false
}

function normalizeTodoId(raw: unknown): TodoId | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  return key && Object.hasOwn(TODO_LOOKUP, key) ? TODO_LOOKUP[key] : null
}

function normalizeHatId(raw: unknown): HatId | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  return key && Object.hasOwn(HAT_LOOKUP, key) ? HAT_LOOKUP[key] : null
}

export interface TodoProgressSummary {
  readonly completed: readonly TodoId[]
  readonly remaining: readonly TodoId[]
  readonly doneCount: number
  readonly totalCount: number
  readonly ratio: number
  readonly allDone: boolean
}

function summarizeTodoProgress(completedRaw: Iterable<unknown> | null | undefined): TodoProgressSummary {
  const doneSet = new Set<TodoId>()
  if (completedRaw && typeof completedRaw === "object" && Symbol.iterator in completedRaw) {
    for (const raw of completedRaw) {
      const id = normalizeTodoId(raw)
      if (id) doneSet.add(id)
    }
  }
  const completed: TodoId[] = []
  const remaining: TodoId[] = []
  for (const id of TODO_IDS) {
    if (doneSet.has(id)) {
      completed.push(id)
    } else {
      remaining.push(id)
    }
  }
  const totalCount = TODO_IDS.length
  const doneCount = completed.length
  const rawRatio = totalCount > 0 ? doneCount / totalCount : 0
  const out = Object.create(null) as Record<string, unknown>
  out.completed = Object.freeze(completed)
  out.remaining = Object.freeze(remaining)
  out.doneCount = doneCount
  out.totalCount = totalCount
  out.ratio = rawRatio === 0 ? 0 : rawRatio
  out.allDone = doneCount === totalCount
  return Object.freeze(out) as unknown as TodoProgressSummary
}

export interface HatWardrobeSummary {
  readonly sparks: number
  readonly owned: readonly HatId[]
  readonly wearing: HatId | null
  readonly affordableUnowned: readonly HatId[]
  readonly spentSparks: number
  readonly sparksNeededForAll: number
}

function summarizeHatWardrobe(purse: Partial<Purse> | null | undefined): HatWardrobeSummary {
  const rawSparks = purse && typeof purse.sparks === "number" && Number.isFinite(purse.sparks)
    ? Math.min(Number.MAX_SAFE_INTEGER, Math.max(0, Math.floor(purse.sparks)))
    : 0
  const sparks = rawSparks === 0 ? 0 : rawSparks

  const ownedSet = new Set<HatId>()
  if (purse && Array.isArray(purse.owned)) {
    for (const item of purse.owned) {
      const id = normalizeHatId(item)
      if (id) ownedSet.add(id)
    }
  }

  const owned: HatId[] = []
  const affordableUnowned: HatId[] = []
  let spentSparks = 0
  let unownedCost = 0

  for (const hat of HATS) {
    if (ownedSet.has(hat.id)) {
      owned.push(hat.id)
      spentSparks += hat.cost
    } else {
      unownedCost += hat.cost
      if (sparks >= hat.cost) {
        affordableUnowned.push(hat.id)
      }
    }
  }

  const normalizedWearing = purse ? normalizeHatId(purse.wearing) : null
  const wearing = normalizedWearing && ownedSet.has(normalizedWearing) ? normalizedWearing : null
  const needed = Math.max(0, unownedCost - sparks)

  const out = Object.create(null) as Record<string, unknown>
  out.sparks = sparks
  out.owned = Object.freeze(owned)
  out.wearing = wearing
  out.affordableUnowned = Object.freeze(affordableUnowned)
  out.spentSparks = spentSparks === 0 ? 0 : spentSparks
  out.sparksNeededForAll = needed === 0 ? 0 : needed
  return Object.freeze(out) as unknown as HatWardrobeSummary
}

export {
  HAT_IDS,
  HAT_REGISTRY,
  TODO_IDS,
  TODO_REGISTRY,
  TOTAL_WARDROBE_COST,
  normalizeHatId,
  normalizeTodoId,
  summarizeHatWardrobe,
  summarizeTodoProgress,
}

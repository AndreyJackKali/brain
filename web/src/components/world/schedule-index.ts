import { DUTIES, SLOTS, slotStart, type Duty, type DutyId, type Slot } from "./day"
import { PLATFORMS, type PlatformId } from "./layout"
import { HANDS, type Hand } from "./skills"

const DUTY_IDS = Object.freeze(Object.keys(DUTIES) as readonly DutyId[])
const HAND_IDS = Object.freeze(Object.keys(HANDS) as readonly Hand[])
const PLATFORM_IDS = Object.freeze(PLATFORMS.map((p) => p.id) as readonly PlatformId[])
const MINUTES_PER_DAY = 24 * 60

const DUTY_LOOKUP: Record<string, DutyId> = Object.assign(
  Object.create(null) as Record<string, DutyId>,
  Object.fromEntries(DUTY_IDS.map((id) => [id, id]))
)

const HAND_LOOKUP: Record<string, Hand> = Object.assign(
  Object.create(null) as Record<string, Hand>,
  Object.fromEntries(HAND_IDS.map((id) => [id, id]))
)

const PLATFORM_LOOKUP: Record<string, PlatformId> = Object.assign(
  Object.create(null) as Record<string, PlatformId>,
  Object.fromEntries(PLATFORM_IDS.map((id) => [id, id]))
)

const DUTY_REGISTRY: Readonly<Record<DutyId, Readonly<Duty>>> = Object.freeze(
  Object.assign(
    Object.create(null) as Record<DutyId, Readonly<Duty>>,
    Object.fromEntries(
      DUTY_IDS.map((id) => {
        const d = DUTIES[id]
        return [
          id,
          Object.freeze({
            ...d,
            screen: Object.freeze([...d.screen]),
            thoughts: Object.freeze([...d.thoughts]),
            say: Object.freeze([...d.say]),
            hands: Object.freeze([...d.hands]),
          }) as unknown as Readonly<Duty>,
        ]
      })
    )
  )
)

function buildDutiesByPlatform(): Readonly<Record<PlatformId, readonly DutyId[]>> {
  const buckets = Object.create(null) as Record<PlatformId, DutyId[]>
  for (const pid of PLATFORM_IDS) {
    buckets[pid] = []
  }
  for (const did of DUTY_IDS) {
    buckets[DUTIES[did].on].push(did)
  }
  const out = Object.create(null) as Record<PlatformId, readonly DutyId[]>
  for (const pid of PLATFORM_IDS) {
    out[pid] = Object.freeze(buckets[pid])
  }
  return Object.freeze(out)
}

function buildDutiesByHand(): Readonly<Record<Hand, readonly DutyId[]>> {
  const buckets = Object.create(null) as Record<Hand, DutyId[]>
  for (const hid of HAND_IDS) {
    buckets[hid] = []
  }
  for (const did of DUTY_IDS) {
    for (const hid of DUTIES[did].hands) {
      if (!buckets[hid].includes(did)) {
        buckets[hid].push(did)
      }
    }
  }
  const out = Object.create(null) as Record<Hand, readonly DutyId[]>
  for (const hid of HAND_IDS) {
    out[hid] = Object.freeze(buckets[hid])
  }
  return Object.freeze(out)
}

const DUTIES_BY_PLATFORM = buildDutiesByPlatform()
const DUTIES_BY_HAND = buildDutiesByHand()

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

function normalizeDutyId(raw: unknown): DutyId | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  return key && Object.hasOwn(DUTY_LOOKUP, key) ? DUTY_LOOKUP[key] : null
}

function normalizeHandId(raw: unknown): Hand | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  return key && Object.hasOwn(HAND_LOOKUP, key) ? HAND_LOOKUP[key] : null
}

function selectDutiesForHand(rawHand: unknown): readonly DutyId[] {
  const hand = normalizeHandId(rawHand)
  return hand ? DUTIES_BY_HAND[hand] : Object.freeze([])
}

function selectDutiesOnPlatform(rawPlatform: unknown): readonly DutyId[] {
  if (typeof rawPlatform !== "string" || hasUnsafeControlOrFormatChar(rawPlatform)) {
    return Object.freeze([])
  }
  const key = rawPlatform.trim().toLowerCase()
  if (!key || !Object.hasOwn(PLATFORM_LOOKUP, key)) return Object.freeze([])
  return DUTIES_BY_PLATFORM[PLATFORM_LOOKUP[key]]
}

export interface NextBookedSlot {
  readonly slot: Readonly<Slot>
  readonly startUtcMinutes: number
  readonly startsInMinutes: number
}

function mod(n: number, m: number): number {
  return ((n % m) + m) % m
}

function findNextBookedSlot(ms: number, rawDuty?: unknown): NextBookedSlot | null {
  if (typeof ms !== "number" || !Number.isFinite(ms)) return null
  let filterDuty: DutyId | null = null
  if (rawDuty !== undefined) {
    filterDuty = normalizeDutyId(rawDuty)
    if (!filterDuty) return null
  }
  const nowMin = mod(ms / 60_000, MINUTES_PER_DAY)
  let best: NextBookedSlot | null = null

  for (const slot of SLOTS) {
    if (filterDuty && slot.duty !== filterDuty) continue
    const startUtc = slotStart(slot)
    if (!Number.isFinite(startUtc)) continue
    const rawWait = mod(startUtc - nowMin, MINUTES_PER_DAY)
    const startsIn = rawWait === 0 ? 0 : rawWait
    if (!best || startsIn < best.startsInMinutes) {
      const entry = Object.create(null) as Record<string, unknown>
      entry.slot = Object.freeze({ ...slot })
      entry.startUtcMinutes = startUtc === 0 ? 0 : startUtc
      entry.startsInMinutes = startsIn
      best = Object.freeze(entry) as unknown as NextBookedSlot
    }
  }
  return best
}

export {
  DUTIES_BY_HAND,
  DUTIES_BY_PLATFORM,
  DUTY_IDS,
  DUTY_REGISTRY,
  HAND_IDS,
  findNextBookedSlot,
  normalizeDutyId,
  normalizeHandId,
  selectDutiesForHand,
  selectDutiesOnPlatform,
}

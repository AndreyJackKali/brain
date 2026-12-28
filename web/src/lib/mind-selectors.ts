import type { MindFeed, Outcome, Reflection, Tone, Trigger } from "./mind"

const MIND_TRIGGERS = Object.freeze([
  "mention",
  "chart",
  "morning",
  "moon",
  "calendar",
  "task",
  "narrative",
  "article",
  "quote",
  "lore",
] as const satisfies readonly Trigger[])

const MIND_TONES = Object.freeze([
  "friendly",
  "neutral",
  "negative",
  "hostile",
  "confused",
] as const satisfies readonly Tone[])

const MIND_OUTCOMES = Object.freeze([
  "posted",
  "dry-run",
  "skipped",
  "held",
  "failed",
] as const satisfies readonly Outcome[])

const TRIGGER_LOOKUP: Record<string, Trigger> = Object.assign(
  Object.create(null) as Record<string, Trigger>,
  Object.fromEntries(MIND_TRIGGERS.map((t) => [t, t]))
)

const TONE_LOOKUP: Record<string, Tone> = Object.assign(
  Object.create(null) as Record<string, Tone>,
  Object.fromEntries(MIND_TONES.map((t) => [t, t]))
)

const OUTCOME_LOOKUP: Record<string, Outcome> = Object.assign(
  Object.create(null) as Record<string, Outcome>,
  Object.fromEntries(MIND_OUTCOMES.map((o) => [o, o]))
)

const FORBIDDEN_KEYS = new Set(["__proto__", "constructor", "prototype", "toString", "valueOf"])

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

function normalizeMindTrigger(raw: unknown): Trigger | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  return key && Object.hasOwn(TRIGGER_LOOKUP, key) ? TRIGGER_LOOKUP[key] : null
}

function normalizeMindTone(raw: unknown): Tone | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  return key && Object.hasOwn(TONE_LOOKUP, key) ? TONE_LOOKUP[key] : null
}

function normalizeMindOutcome(raw: unknown): Outcome | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  return key && Object.hasOwn(OUTCOME_LOOKUP, key) ? OUTCOME_LOOKUP[key] : null
}

function isUsableReflection(raw: unknown): raw is Reflection {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return false
  const item = raw as Partial<Reflection>
  if (
    typeof item.id !== "string" ||
    !item.id.trim() ||
    FORBIDDEN_KEYS.has(item.id.trim()) ||
    hasUnsafeControlOrFormatChar(item.id)
  ) {
    return false
  }
  if (typeof item.at !== "string" || Number.isNaN(Date.parse(item.at)) || hasUnsafeControlOrFormatChar(item.at)) {
    return false
  }
  return (
    normalizeMindTrigger(item.trigger) !== null &&
    normalizeMindTone(item.tone) !== null &&
    normalizeMindOutcome(item.outcome) !== null &&
    Array.isArray(item.tools)
  )
}

function indexMindReflections(
  feed: MindFeed | null | undefined
): Readonly<Record<string, Readonly<Reflection>>> {
  const byId = Object.create(null) as Record<string, Readonly<Reflection>>
  if (!feed || feed.source !== "live" || !Array.isArray(feed.reflections)) {
    return Object.freeze(byId)
  }
  for (const r of feed.reflections) {
    if (!isUsableReflection(r)) continue
    const id = r.id.trim()
    if (!Object.hasOwn(byId, id)) {
      byId[id] = Object.freeze({ ...r, id })
    }
  }
  return Object.freeze(byId)
}

function selectReflectionsByTrigger(
  feed: MindFeed | null | undefined,
  rawTrigger: unknown
): readonly Readonly<Reflection>[] {
  const trigger = normalizeMindTrigger(rawTrigger)
  if (!trigger || !feed || feed.source !== "live" || !Array.isArray(feed.reflections)) {
    return Object.freeze([])
  }
  const out: Readonly<Reflection>[] = []
  for (const r of feed.reflections) {
    if (isUsableReflection(r) && normalizeMindTrigger(r.trigger) === trigger) {
      out.push(Object.freeze({ ...r }))
    }
  }
  return Object.freeze(out)
}

function tallyMindOutcomes(
  feed: MindFeed | null | undefined
): Readonly<Record<Outcome, number>> | undefined {
  if (!feed || feed.source !== "live" || !Array.isArray(feed.reflections)) {
    return undefined
  }
  const counts = Object.create(null) as Record<Outcome, number>
  for (const outcome of MIND_OUTCOMES) {
    counts[outcome] = 0
  }
  for (const r of feed.reflections) {
    if (!isUsableReflection(r)) continue
    const outcome = normalizeMindOutcome(r.outcome)
    if (outcome) {
      counts[outcome] += 1
    }
  }
  return Object.freeze(counts)
}

function tallyMindToolCalls(
  feed: MindFeed | null | undefined
): Readonly<Record<string, number>> | undefined {
  if (!feed || feed.source !== "live" || !Array.isArray(feed.reflections)) {
    return undefined
  }
  const counts = Object.create(null) as Record<string, number>
  for (const r of feed.reflections) {
    if (!isUsableReflection(r)) continue
    for (const tool of r.tools) {
      if (!tool || typeof tool !== "object" || typeof tool.name !== "string") continue
      const name = tool.name.trim()
      if (!name || FORBIDDEN_KEYS.has(name) || hasUnsafeControlOrFormatChar(name)) continue
      counts[name] = (Object.hasOwn(counts, name) ? counts[name] : 0) + 1
    }
  }
  return Object.freeze(counts)
}

export {
  MIND_OUTCOMES,
  MIND_TONES,
  MIND_TRIGGERS,
  indexMindReflections,
  normalizeMindOutcome,
  normalizeMindTone,
  normalizeMindTrigger,
  selectReflectionsByTrigger,
  tallyMindOutcomes,
  tallyMindToolCalls,
}

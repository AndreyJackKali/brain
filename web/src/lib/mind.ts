/**
 * The journal, as the bot serves it at GET /mind: one reflection per turn.
 * Nothing here is invented: when the bot cannot be reached the page says so
 * and shows no turns.
 */

import { readApi } from './api'
import { isValidTotals, type LaneTotals, type Tokens, type Totals } from './ledger'

export type Trigger = 'mention' | 'chart' | 'morning' | 'moon' | 'calendar' | 'task' | 'narrative' | 'article' | 'quote' | 'lore'
export type Tone = 'friendly' | 'neutral' | 'negative' | 'hostile' | 'confused'
export type Outcome = 'posted' | 'dry-run' | 'skipped' | 'held' | 'failed'

const TRIGGERS = new Set<Trigger>(['mention', 'chart', 'morning', 'moon', 'calendar', 'task', 'narrative', 'article', 'quote', 'lore'])
const TONES = new Set<Tone>(['friendly', 'neutral', 'negative', 'hostile', 'confused'])
const OUTCOMES = new Set<Outcome>(['posted', 'dry-run', 'skipped', 'held', 'failed'])

export interface ToolCall {
  name: string
  /** One line on what came back, never the raw payload. */
  result: string
}

export interface Reflection {
  id: string
  at: string
  trigger: Trigger
  /** What arrived. Handles are left out on purpose. */
  incoming: string
  tone: Tone
  /** What memory said about the person and the topic, summarised. */
  recalled: string[]
  tools: ToolCall[]
  /** The reasoning, in the account's own words. */
  thinking: string
  /** The reply, chart caption, or task output. */
  said: string
  /** Things it decided against, and why. */
  declined: string[]
  outcome: Outcome
  outcomeNote?: string
}

export interface MindFeed {
  /** `unavailable` when the bot could not be reached; the rest is then empty. */
  source: 'live' | 'unavailable'
  generatedAt: string
  status: {
    mode: 'langgraph' | 'simple'
    dryRun: boolean
    model: string
    queue: { pending: number; done: number; failed: number }
  }
  /** The running token count, when the bot has a ledger; undefined when unknown, never zeros. */
  totals?: Totals
  reflections: Reflection[]
}

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/
const ISO_TIMESTAMP = /^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(Z|([+-])(\d{2}):(\d{2}))$/
const CONTROL_CHARS = /[\u0000-\u001f\u007f-\u009f]/
const UNSAFE_PROSE_CONTROLS = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f]/

function isPlainObject(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null && !Array.isArray(v)
}

function isValidIsoTimestamp(v: unknown): v is string {
  if (typeof v !== 'string') return false
  const match = ISO_TIMESTAMP.exec(v)
  if (!match) return false
  const [, datePart, hh, mm, ss, zone, , offH, offM] = match
  const hour = Number(hh)
  const minute = Number(mm)
  const second = ss === undefined ? 0 : Number(ss)
  if (hour > 23 || minute > 59 || second > 59) return false
  if (zone !== 'Z' && (Number(offH) > 23 || Number(offM) > 59)) return false
  const dm = ISO_DATE.exec(datePart)
  if (!dm || Number(dm[1]) < 1) return false
  const day = new Date(`${datePart}T00:00:00Z`)
  if (Number.isNaN(day.getTime()) || day.toISOString().slice(0, 10) !== datePart) return false
  return !Number.isNaN(Date.parse(v))
}

function isCleanNonEmptyToken(v: unknown): v is string {
  return typeof v === 'string' && v.trim().length > 0 && !CONTROL_CHARS.test(v)
}

function isSafeProse(v: unknown): v is string {
  return typeof v === 'string' && !UNSAFE_PROSE_CONTROLS.test(v)
}

function isWholeCount(v: unknown): v is number {
  return typeof v === 'number' && Number.isSafeInteger(v) && v >= 0
}

function isSafeStringArray(v: unknown): v is string[] {
  return Array.isArray(v) && v.every(isSafeProse)
}

function isValidToolCall(v: unknown): v is ToolCall {
  return isPlainObject(v) && isCleanNonEmptyToken(v.name) && isSafeProse(v.result)
}

function isValidReflection(v: unknown): v is Reflection {
  if (!isPlainObject(v)) return false
  if (!isCleanNonEmptyToken(v.id)) return false
  if (!isValidIsoTimestamp(v.at)) return false
  if (!TRIGGERS.has(v.trigger as Trigger) || !TONES.has(v.tone as Tone) || !OUTCOMES.has(v.outcome as Outcome)) {
    return false
  }
  if (!isSafeProse(v.incoming) || !isSafeProse(v.thinking) || !isSafeProse(v.said)) return false
  if (!isSafeStringArray(v.recalled) || !isSafeStringArray(v.declined)) return false
  if (!Array.isArray(v.tools) || !v.tools.every(isValidToolCall)) return false
  if (v.outcomeNote !== undefined && !isSafeProse(v.outcomeNote)) return false
  return true
}

function isValidMindPayload(body: unknown): body is MindFeed {
  if (!isPlainObject(body)) return false
  if (!isValidIsoTimestamp(body.generatedAt)) return false
  if (!Array.isArray(body.reflections) || !body.reflections.every(isValidReflection)) return false
  const seenIds = new Set<string>()
  for (const r of body.reflections) {
    if (seenIds.has(r.id)) return false
    seenIds.add(r.id)
  }
  if (body.totals !== undefined && !isValidTotals(body.totals)) return false
  if (!isPlainObject(body.status)) return false
  const status = body.status
  if (status.mode !== 'langgraph' && status.mode !== 'simple') return false
  if (typeof status.dryRun !== 'boolean' || !isCleanNonEmptyToken(status.model)) return false
  if (!isPlainObject(status.queue)) return false
  const queue = status.queue
  return isWholeCount(queue.pending) && isWholeCount(queue.done) && isWholeCount(queue.failed)
}

function cloneTokens(t: Tokens): Tokens {
  return { input: t.input, output: t.output, reasoning: t.reasoning, cached: t.cached, total: t.total }
}

function cloneLaneTotals(lt: LaneTotals): LaneTotals {
  const out: LaneTotals = { calls: lt.calls, tokens: cloneTokens(lt.tokens) }
  if (lt.first !== undefined) out.first = lt.first
  if (lt.last !== undefined) out.last = lt.last
  return out
}

function cloneTotals(totals: Totals): Totals {
  const sources: Record<string, LaneTotals> = {}
  for (const [k, v] of Object.entries(totals.sources)) {
    sources[k] = cloneLaneTotals(v)
  }
  return {
    lanes: {
      mascot: cloneLaneTotals(totals.lanes.mascot),
      brain: cloneLaneTotals(totals.lanes.brain),
    },
    sources,
  }
}

function cloneReflection(r: Reflection): Reflection {
  const out: Reflection = {
    id: r.id,
    at: r.at,
    trigger: r.trigger,
    incoming: r.incoming,
    tone: r.tone,
    recalled: [...r.recalled],
    tools: r.tools.map((t) => ({ name: t.name, result: t.result })),
    thinking: r.thinking,
    said: r.said,
    declined: [...r.declined],
    outcome: r.outcome,
  }
  if (r.outcomeNote !== undefined) out.outcomeNote = r.outcomeNote
  return out
}

/** The live feed is GET /mind on the bot. Unreachable, it is empty and says so. */
export async function loadMind(): Promise<MindFeed> {
  const feed = await readApi<MindFeed>('/mind', {
    check: isValidMindPayload,
  })
  if (!feed) {
    return {
      source: 'unavailable',
      generatedAt: new Date().toISOString(),
      status: { mode: 'langgraph', dryRun: false, model: '—', queue: { pending: 0, done: 0, failed: 0 } },
      reflections: [],
    }
  }
  const result: MindFeed = {
    source: 'live',
    generatedAt: feed.generatedAt,
    status: {
      mode: feed.status.mode,
      dryRun: feed.status.dryRun,
      model: feed.status.model,
      queue: {
        pending: feed.status.queue.pending,
        done: feed.status.queue.done,
        failed: feed.status.queue.failed,
      },
    },
    reflections: feed.reflections.map(cloneReflection),
  }
  if (feed.totals !== undefined) result.totals = cloneTotals(feed.totals)
  return result
}

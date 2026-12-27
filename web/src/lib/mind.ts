/**
 * The journal, as the bot serves it at GET /mind: one reflection per turn.
 * Nothing here is invented: when the bot cannot be reached the page says so
 * and shows no turns.
 */

import { readApi } from './api'
import { isValidTotals, type Totals } from './ledger'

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
const ISO_TIMESTAMP = /^(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/
const CONTROL_CHARS = /[\u0000-\u001f\u007f-\u009f]/

function isPlainObject(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null && !Array.isArray(v)
}

function isValidIsoTimestamp(v: unknown): v is string {
  if (typeof v !== 'string') return false
  const match = ISO_TIMESTAMP.exec(v)
  if (!match) return false
  const datePart = match[1]
  const dm = ISO_DATE.exec(datePart)
  if (!dm || Number(dm[1]) < 1) return false
  const day = new Date(`${datePart}T00:00:00Z`)
  if (Number.isNaN(day.getTime()) || day.toISOString().slice(0, 10) !== datePart) return false
  return !Number.isNaN(Date.parse(v))
}

function isCleanNonEmptyToken(v: unknown): v is string {
  return typeof v === 'string' && v.trim().length > 0 && !CONTROL_CHARS.test(v)
}

function isWholeCount(v: unknown): v is number {
  return typeof v === 'number' && Number.isSafeInteger(v) && v >= 0
}

function isStringArray(v: unknown): v is string[] {
  return Array.isArray(v) && v.every((item) => typeof item === 'string')
}

function isValidToolCall(v: unknown): v is ToolCall {
  return isPlainObject(v) && isCleanNonEmptyToken(v.name) && typeof v.result === 'string'
}

function isValidReflection(v: unknown): v is Reflection {
  if (!isPlainObject(v)) return false
  if (!isCleanNonEmptyToken(v.id)) return false
  if (!isValidIsoTimestamp(v.at)) return false
  if (!TRIGGERS.has(v.trigger as Trigger) || !TONES.has(v.tone as Tone) || !OUTCOMES.has(v.outcome as Outcome)) {
    return false
  }
  if (typeof v.incoming !== 'string' || typeof v.thinking !== 'string' || typeof v.said !== 'string') return false
  if (!isStringArray(v.recalled) || !isStringArray(v.declined)) return false
  if (!Array.isArray(v.tools) || !v.tools.every(isValidToolCall)) return false
  if (v.outcomeNote !== undefined && typeof v.outcomeNote !== 'string') return false
  return true
}

function isValidMindPayload(body: unknown): body is MindFeed {
  if (!isPlainObject(body)) return false
  if (!isValidIsoTimestamp(body.generatedAt)) return false
  if (!Array.isArray(body.reflections) || !body.reflections.every(isValidReflection)) return false
  if (body.totals !== undefined && !isValidTotals(body.totals)) return false
  if (!isPlainObject(body.status)) return false
  const status = body.status
  if (status.mode !== 'langgraph' && status.mode !== 'simple') return false
  if (typeof status.dryRun !== 'boolean' || !isCleanNonEmptyToken(status.model)) return false
  if (!isPlainObject(status.queue)) return false
  const queue = status.queue
  return isWholeCount(queue.pending) && isWholeCount(queue.done) && isWholeCount(queue.failed)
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
  return { ...feed, source: 'live' }
}

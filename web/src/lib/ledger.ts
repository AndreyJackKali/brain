/**
 * The inference ledger: one row per model call, and the running token count.
 *
 * Served at GET /ledger by Teeny's previous runtime (MIND_API_URL), which no
 * longer runs; the current spine serves no such API. Each row is what
 * the model was shown short of the system prompt, what it reasoned, what came
 * back, and what it cost. The prompt is committed to by digest and never
 * served. Nothing here is invented: when the bot cannot be reached there are
 * no totals at all (never zeros) and the page says so or leaves the widget out.
 */

import { readApi } from './api'

/** Who spent the tokens. */
export type Lane = 'mascot' | 'brain'

export interface Tokens {
  input: number
  output: number
  /** Output tokens the provider reported as reasoning. Part of `output`. */
  reasoning: number
  /** Input tokens served from cache. Part of `input`. */
  cached: number
  total: number
}

export interface LedgerMessage {
  role: 'user' | 'assistant' | 'tool'
  tool?: string
  text: string
}

export interface Inference {
  id: string
  at: string
  lane: Lane
  /** A surface on the mascot's lane (`reply`, `chart`, `judge`...), an agent id on the brain's. */
  source: string
  /** The brain's own word for the call. */
  kind?: string
  model: string
  input?: LedgerMessage[]
  reasoning?: string
  output?: string
  tokens: Tokens
  responseId?: string
  digest?: string
  promptDigest?: string
  durationMs?: number
}

export interface LaneTotals {
  calls: number
  tokens: Tokens
  first?: string
  last?: string
}

export interface Totals {
  lanes: Record<Lane, LaneTotals>
  sources: Record<string, LaneTotals>
}

export interface LedgerFeed {
  /** `unavailable` when the bot could not be reached: no totals, no rows. */
  source: 'live' | 'unavailable'
  generatedAt: string
  /** Undefined when unavailable: an unknown count is not a count of zero. */
  totals?: Totals
  entries: Inference[]
}

/**
 * The two lanes the bot keeps: `mascot` is the account itself -- every reply,
 * chart, morning post, judge and critic call -- and `brain` is the
 * brain's own agents and scheduled playbooks. The
 * counter shows them as one figure; the ledger tells them apart by source.
 */
export const LANE_META: Readonly<Record<Lane, Readonly<{ name: string; blurb: string }>>> = Object.freeze({
  mascot: Object.freeze({ name: 'the account', blurb: 'replies, charts, the morning post, the judge and the critic' }),
  brain: Object.freeze({ name: 'the brain', blurb: 'the agents behind the playbooks and the scheduled jobs' }),
})

export const LANES: readonly Lane[] = Object.freeze(['mascot', 'brain'])
const ROLES = new Set<LedgerMessage['role']>(['user', 'assistant', 'tool'])
const FORBIDDEN_KEYS = new Set(['__proto__', 'constructor', 'prototype'])
const CONTROL_OR_INVISIBLE_ONLY = /^[\s\u00ad\u115f\u1160\u17b4\u17b5\u180e\u200b-\u200f\u2028\u2029\u2060-\u2069\u2800\u3164\ufe00-\ufe0f\ufeff\uffa0]*$/
const ASCII_CONTROL = /[\u0000-\u001f\u007f-\u009f]/
const ISO_TIMESTAMP = /^(\d{4}-\d{2}-\d{2})T([01]\d|2[0-3]):([0-5]\d)(?::([0-5]\d)(?:\.\d{1,9})?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)$/

function isRealCalendarDate(isoDate: string): boolean {
  const d = new Date(`${isoDate}T00:00:00Z`)
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === isoDate
}

function isValidIsoTimestamp(v: unknown): v is string {
  if (typeof v !== 'string') return false
  const match = ISO_TIMESTAMP.exec(v)
  if (!match || !isRealCalendarDate(match[1])) return false
  return Number.isFinite(Date.parse(v))
}

export function zeroTokens(): Tokens {
  return { input: 0, output: 0, reasoning: 0, cached: 0, total: 0 }
}

/** Every token in every lane, as one figure. */
export function grandTotal(totals: Totals): { calls: number; tokens: Tokens } {
  const calls = LANES.reduce((sum, lane) => sum + totals.lanes[lane].calls, 0)
  const tokens = LANES.reduce<Tokens>(
    (sum, lane) => {
      const t = totals.lanes[lane].tokens
      return {
        input: sum.input + t.input,
        output: sum.output + t.output,
        reasoning: sum.reasoning + t.reasoning,
        cached: sum.cached + t.cached,
        total: sum.total + t.total,
      }
    },
    zeroTokens(),
  )
  return { calls, tokens }
}

function isPlainObject(v: unknown): v is Record<string, unknown> {
  if (typeof v !== 'object' || v === null || Array.isArray(v)) return false
  const proto = Object.getPrototypeOf(v)
  return proto === null || proto === Object.prototype
}

function isCleanIdentifier(v: unknown): v is string {
  return (
    typeof v === 'string'
    && !ASCII_CONTROL.test(v)
    && !CONTROL_OR_INVISIBLE_ONLY.test(v)
  )
}

function isWholeCount(v: unknown): v is number {
  return typeof v === 'number' && Number.isSafeInteger(v) && v >= 0
}

function isOptionalString(v: unknown): v is string | undefined {
  return v === undefined || typeof v === 'string'
}

function isValidTokens(v: unknown): v is Tokens {
  if (!isPlainObject(v)) return false
  return (
    isWholeCount(v.input)
    && isWholeCount(v.output)
    && isWholeCount(v.reasoning)
    && isWholeCount(v.cached)
    && isWholeCount(v.total)
    && v.cached <= v.input
    && v.reasoning <= v.output
    && Number.isSafeInteger(v.input + v.output)
    && v.total === v.input + v.output
  )
}

function isValidLaneTotals(v: unknown): v is LaneTotals {
  if (!isPlainObject(v)) return false
  if (!isWholeCount(v.calls) || !isValidTokens(v.tokens)) return false
  if (v.first !== undefined && !isValidIsoTimestamp(v.first)) return false
  if (v.last !== undefined && !isValidIsoTimestamp(v.last)) return false
  if (v.first !== undefined && v.last !== undefined && Date.parse(v.first) > Date.parse(v.last)) return false
  if (v.calls === 0 && (v.tokens.total > 0 || v.first !== undefined || v.last !== undefined)) return false
  return true
}

export function isValidTotals(v: unknown): v is Totals {
  if (!isPlainObject(v) || !isPlainObject(v.lanes) || !isPlainObject(v.sources)) return false
  const lanes = v.lanes
  if (!LANES.every((lane) => Object.hasOwn(lanes, lane) && isValidLaneTotals(lanes[lane]))) return false
  for (const key of Object.keys(v.sources)) {
    if (!isCleanIdentifier(key) || FORBIDDEN_KEYS.has(key) || !isValidLaneTotals(v.sources[key])) return false
  }
  return true
}

function isValidLedgerMessage(v: unknown): v is LedgerMessage {
  if (!isPlainObject(v)) return false
  if (!ROLES.has(v.role as LedgerMessage['role']) || typeof v.text !== 'string') return false
  if (v.tool !== undefined && !isCleanIdentifier(v.tool)) return false
  return true
}

function isValidInference(v: unknown): v is Inference {
  if (!isPlainObject(v)) return false
  if (!isCleanIdentifier(v.id)) return false
  if (!isValidIsoTimestamp(v.at)) return false
  if (v.lane !== 'mascot' && v.lane !== 'brain') return false
  if (!isCleanIdentifier(v.source)) return false
  if (!isCleanIdentifier(v.model)) return false
  if (
    !isOptionalString(v.kind)
    || !isOptionalString(v.reasoning)
    || !isOptionalString(v.output)
    || !isOptionalString(v.responseId)
    || !isOptionalString(v.digest)
    || !isOptionalString(v.promptDigest)
  ) {
    return false
  }
  if (!isValidTokens(v.tokens)) return false
  if (v.input !== undefined && (!Array.isArray(v.input) || !v.input.every(isValidLedgerMessage))) return false
  if (v.durationMs !== undefined && (typeof v.durationMs !== 'number' || !Number.isFinite(v.durationMs) || v.durationMs < 0)) {
    return false
  }
  return true
}

function isValidLedgerPayload(body: unknown): body is LedgerFeed {
  if (!isPlainObject(body)) return false
  if (body.source !== undefined && body.source !== 'live') return false
  if (!isValidIsoTimestamp(body.generatedAt)) return false
  if (!isValidTotals(body.totals)) return false
  if (!Array.isArray(body.entries) || !body.entries.every(isValidInference)) return false
  return true
}

function sortedLaneTimes(totals: Totals, field: 'first' | 'last'): string[] {
  return LANES.map((lane) => totals.lanes[lane]?.[field])
    .filter((v): v is string => isValidIsoTimestamp(v))
    .map((raw) => ({ raw, ms: Date.parse(raw) }))
    .filter((item) => Number.isFinite(item.ms))
    .sort((a, b) => a.ms - b.ms || a.raw.localeCompare(b.raw))
    .map((item) => item.raw)
}

/** The oldest call counted, across lanes; undefined until there is one. */
export function countingSince(totals: Totals): string | undefined {
  return sortedLaneTimes(totals, 'first')[0]
}

/** The newest call counted, across lanes. */
export function lastCall(totals: Totals): string | undefined {
  const times = sortedLaneTimes(totals, 'last')
  return times[times.length - 1]
}

/** The live ledger is GET /ledger on the bot. Unreachable, it is empty and says so. */
export async function loadLedger(options: { limit?: number; lane?: Lane } = {}): Promise<LedgerFeed> {
  const safeLimit =
    typeof options.limit === 'number' && Number.isSafeInteger(options.limit) && options.limit > 0
      ? Math.min(options.limit, 500)
      : 60
  const query = new URLSearchParams({ limit: String(safeLimit) })
  if (options.lane && LANES.includes(options.lane)) query.set('lane', options.lane)
  const feed = await readApi<LedgerFeed>(`/ledger?${query}`, {
    check: isValidLedgerPayload,
  })
  if (!feed) return { source: 'unavailable', generatedAt: new Date().toISOString(), entries: [] }
  return { ...feed, source: 'live' }
}

export type TotalsReading = { source: 'live'; totals: Totals } | { source: 'unavailable'; totals?: undefined }

/** The totals alone, never cached: what the counter polls. Unreachable, there is no figure at all. */
export async function loadTotals(): Promise<TotalsReading> {
  const feed = await readApi<LedgerFeed>('/ledger?limit=1', {
    revalidate: 0,
    check: (body): body is LedgerFeed =>
      isPlainObject(body)
      && (body.source === undefined || body.source === 'live')
      && isValidTotals(body.totals),
  })
  return feed?.totals ? { source: 'live', totals: feed.totals } : { source: 'unavailable' }
}

export function formatTokens(n: number): string {
  if (!Number.isFinite(n)) return '—'
  const rounded = Math.round(n)
  return new Intl.NumberFormat('en-US').format(rounded === 0 ? 0 : rounded)
}

/** 1.2M, 38.9M, 412k: for a place where the full number would not fit. */
export function compactTokens(n: number): string {
  if (!Number.isFinite(n)) return '—'
  const sign = n < 0 ? '-' : ''
  const abs = Math.abs(n)
  if (abs >= 999_950_000) return `${sign}${(abs / 1_000_000_000).toFixed(2)}B`
  if (abs >= 999_500) return `${sign}${(abs / 1_000_000).toFixed(1)}M`
  if (abs >= 10_000) return `${sign}${Math.round(abs / 1_000)}k`
  return formatTokens(n)
}

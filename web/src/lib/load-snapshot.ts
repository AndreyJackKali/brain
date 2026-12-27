/**
 * Builds the home page's snapshot from the same loaders it used to call on
 * every request. Runs once, at build time.
 */

import { loadReceipts, type Receipt, type Receipts } from './receipts'
import { checkSnapshot, type HomeSnapshot } from './snapshot'
import { loadStats, STAT_METRICS, type Stat, type StatSource, type Stats } from './stats'

const CANONICAL_DIARY_URL = 'https://github.com/tiny-terminal/diary'
const FALLBACK_RECEIPTS_URL = `${CANONICAL_DIARY_URL}/tree/main/receipts`
const FALLBACK_STATS_URL = `${CANONICAL_DIARY_URL}/blob/main/stats/latest.json`

const UNAVAILABLE_RECEIPTS: Receipts = {
  source: 'unavailable',
  url: FALLBACK_RECEIPTS_URL,
  latest: [],
  tally: [],
}

const UNAVAILABLE_STATS: Stats = {
  source: 'unavailable',
  url: FALLBACK_STATS_URL,
}

/** How many of the newest receipts the page keeps, whatever their kind. */
const NEWEST = 5
/** How many of the newest x receipts it keeps besides: my x panel lists four. */
const NEWEST_ON_X = 4

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/
const ISO_TIME = /^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(Z|([+-])(\d{2}):(\d{2}))$/
const KIND = /^[a-z.-]{1,40}$/
const UNSAFE_URL_CHAR =
  /[\u0000-\u001F\u007F-\u009F\u00AD\u061C\u115F\u1160\u17B4\u17B5\u180E\u200B-\u200F\u202A-\u202E\u2060-\u206F\u2800\u3164\uFEFF\uFFA0]/

function hasLoneSurrogate(text: string): boolean {
  for (let i = 0; i < text.length; i += 1) {
    const code = text.charCodeAt(i)
    if (code >= 0xd800 && code <= 0xdbff) {
      const next = i + 1 < text.length ? text.charCodeAt(i + 1) : 0
      if (next < 0xdc00 || next > 0xdfff) return true
      i += 1
    } else if (code >= 0xdc00 && code <= 0xdfff) {
      return true
    }
  }
  return false
}

function validCalendarDate(v: unknown): v is string {
  if (typeof v !== 'string') return false
  const dateMatch = ISO_DATE.exec(v)
  if (!dateMatch || Number(dateMatch[1]) < 1) return false
  const day = new Date(`${v}T00:00:00Z`)
  return !Number.isNaN(day.getTime()) && day.toISOString().slice(0, 10) === v
}

function validIsoTimestamp(v: unknown): v is string {
  if (typeof v !== 'string') return false
  const match = ISO_TIME.exec(v)
  if (!match || !validCalendarDate(match[1])) return false
  const hour = Number(match[2])
  const minute = Number(match[3])
  const second = match[4] === undefined ? 0 : Number(match[4])
  if (hour > 23 || minute > 59 || second > 59) return false
  if (match[5] !== 'Z') {
    const oh = Number(match[7])
    const om = Number(match[8])
    if (oh > 23 || om > 59 || (match[6] === '-' && oh === 0 && om === 0)) return false
  }
  return !Number.isNaN(Date.parse(v))
}

function validHttpUrl(v: unknown): v is string {
  if (
    typeof v !== 'string'
    || !v
    || v !== v.trim()
    || v.includes('\\')
    || hasLoneSurrogate(v)
    || UNSAFE_URL_CHAR.test(v)
  ) {
    return false
  }
  try {
    const parsed = new URL(v)
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return false
    if (parsed.username || parsed.password || !parsed.hostname) return false
    return !parsed.hostname.includes('%') && !/%25/i.test(v)
  } catch {
    return false
  }
}

function sanitizeReceipt(value: unknown, maxSeq?: number): Receipt | null {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null
  const r = value as Partial<Receipt>
  if (typeof r.seq !== 'number' || !Number.isSafeInteger(r.seq) || r.seq <= 0) return null
  if (maxSeq !== undefined && r.seq > maxSeq) return null
  if (!validIsoTimestamp(r.at)) return null
  if (typeof r.kind !== 'string' || !KIND.test(r.kind)) return null
  if (r.url !== undefined && !validHttpUrl(r.url)) {
    return { seq: r.seq, at: r.at, kind: r.kind }
  }
  return r.url === undefined ? { seq: r.seq, at: r.at, kind: r.kind } : { seq: r.seq, at: r.at, kind: r.kind, url: r.url }
}

function sanitizeTally(tally: unknown): Receipts['tally'] {
  if (!Array.isArray(tally)) return []
  const counts = new Map<string, number>()
  for (const row of tally) {
    if (!row || typeof row !== 'object' || Array.isArray(row)) continue
    const item = row as { kind?: unknown; count?: unknown }
    if (typeof item.kind !== 'string') continue
    const kind = item.kind.trim()
    if (!KIND.test(kind)) continue
    if (typeof item.count !== 'number' || !Number.isSafeInteger(item.count) || item.count < 0) continue
    counts.set(kind, Math.min(Number.MAX_SAFE_INTEGER, (counts.get(kind) ?? 0) + item.count))
  }
  return Array.from(counts, ([kind, count]) => ({ kind, count }))
}

function sanitizeWindow(
  win: unknown,
  head: number,
): { from: string; count: number; complete: boolean } | undefined {
  if (head <= 0 || !win || typeof win !== 'object' || Array.isArray(win)) return undefined
  const w = win as { from?: unknown; count?: unknown; complete?: unknown }
  if (!validIsoTimestamp(w.from) && !validCalendarDate(w.from)) return undefined
  if (typeof w.count !== 'number' || !Number.isSafeInteger(w.count) || w.count < 0 || w.count > head) {
    return undefined
  }
  if (typeof w.complete !== 'boolean') return undefined
  return { from: w.from, count: w.count, complete: w.complete }
}

function sanitizeReceipts(rawReceipts: unknown): Receipts {
  if (!rawReceipts || typeof rawReceipts !== 'object' || Array.isArray(rawReceipts)) {
    return { ...UNAVAILABLE_RECEIPTS, latest: [], tally: [] }
  }
  const r = rawReceipts as Partial<Receipts> & { window?: unknown }
  const url = validHttpUrl(r.url) ? r.url : FALLBACK_RECEIPTS_URL
  if (r.source === 'unavailable') {
    return { source: 'unavailable', url, latest: [], tally: [] }
  }
  if (
    r.source !== 'live'
    || typeof r.head !== 'number'
    || !Number.isSafeInteger(r.head)
    || r.head < 0
  ) {
    return { ...UNAVAILABLE_RECEIPTS, url, latest: [], tally: [] }
  }
  const head = r.head
  const latest = head === 0 ? [] : forThePage(r.latest as Receipt[], head)
  const tally = head === 0 ? [] : sanitizeTally(r.tally)
  const win = sanitizeWindow(r.window, head)
  return win ? { source: 'live', url, head, latest, tally, window: win } : { source: 'live', url, head, latest, tally }
}

function sanitizeStats(rawStats: unknown): Stats {
  if (!rawStats || typeof rawStats !== 'object' || Array.isArray(rawStats)) {
    return { ...UNAVAILABLE_STATS }
  }
  const s = rawStats as Partial<Stats> & { date?: unknown; stats?: unknown }
  const url = validHttpUrl(s.url) ? s.url : FALLBACK_STATS_URL
  if (s.source === 'missing' || s.source === 'unavailable') {
    return { source: s.source, url }
  }
  if (s.source !== 'live' || !validCalendarDate(s.date) || !Array.isArray(s.stats)) {
    return { source: 'unavailable', url }
  }
  const seen = new Set<string>()
  const clean: Stat[] = []
  for (const entry of s.stats) {
    if (!entry || typeof entry !== 'object' || Array.isArray(entry)) continue
    const item = entry as { source?: unknown; metric?: unknown; value?: unknown }
    if (typeof item.source !== 'string' || !Object.hasOwn(STAT_METRICS, item.source)) continue
    const source = item.source as StatSource
    const allowed = STAT_METRICS[source] as readonly string[]
    if (typeof item.metric !== 'string' || !allowed.includes(item.metric)) continue
    if (typeof item.value !== 'number' || !Number.isSafeInteger(item.value) || item.value < 0) continue
    const key = `${source}:${item.metric}`
    if (seen.has(key)) continue
    seen.add(key)
    clean.push({ source, metric: item.metric, value: item.value === 0 ? 0 : item.value })
  }
  return { source: 'live', url, date: s.date, stats: clean }
}

/**
 * The receipts the page shows, newest first. A busy hour on GitHub or Moltbook
 * fills the newest few on its own, so my x panel's are picked from every
 * receipt read, not from what is left of x among those.
 */
function forThePage(receipts: Receipt[], maxSeq?: number): Receipt[] {
  if (!Array.isArray(receipts)) return []
  const cleaned: Receipt[] = []
  for (const entry of receipts) {
    const valid = sanitizeReceipt(entry, maxSeq)
    if (valid) cleaned.push(valid)
  }
  const ordered = cleaned.sort((a, b) => b.seq - a.seq)
  const seen = new Set<number>()
  const unique: Receipt[] = []
  for (const r of ordered) {
    if (!seen.has(r.seq)) {
      seen.add(r.seq)
      unique.push(r)
    }
  }
  let onX = 0
  return unique.filter((receipt, i) => {
    const wanted = receipt.kind.startsWith('x.') && onX < NEWEST_ON_X
    if (wanted) onX += 1
    return wanted || i < NEWEST
  })
}

export async function loadHomeSnapshot(): Promise<HomeSnapshot> {
  const generatedAt = new Date().toISOString()
  const [receiptsResult, statsResult] = await Promise.allSettled([
    Promise.resolve().then(() => loadReceipts({ latest: Number.MAX_SAFE_INTEGER })),
    Promise.resolve().then(() => loadStats()),
  ])
  const candidateReceipts =
    receiptsResult.status === 'fulfilled'
      ? sanitizeReceipts(receiptsResult.value)
      : { ...UNAVAILABLE_RECEIPTS, latest: [], tally: [] }
  const candidateStats =
    statsResult.status === 'fulfilled'
      ? sanitizeStats(statsResult.value)
      : { ...UNAVAILABLE_STATS }

  const receipts: Receipts = checkSnapshot({ generatedAt, receipts: candidateReceipts, stats: UNAVAILABLE_STATS })
    ? candidateReceipts
    : { ...UNAVAILABLE_RECEIPTS, latest: [], tally: [] }
  const stats: Stats = checkSnapshot({ generatedAt, receipts: UNAVAILABLE_RECEIPTS, stats: candidateStats })
    ? candidateStats
    : { ...UNAVAILABLE_STATS }

  return { generatedAt, receipts, stats }
}

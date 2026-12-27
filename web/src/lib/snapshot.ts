/**
 * The home page's data as one snapshot. GitHub Pages serves the page as plain
 * files, so nothing is read at request time: the page renders once at build
 * time from this snapshot (src/lib/load-snapshot.ts) and the browser never
 * fetches it again.
 *
 * A snapshot is public input like everything else the page reads, so
 * checkSnapshot tells a well-formed one from anything else.
 */

import type { Receipts } from './receipts'
import { STAT_METRICS, type StatSource, type Stats } from './stats'

export type HomeSnapshot = {
  generatedAt: string
  receipts: Receipts
  stats: Stats
}

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/
const ISO_TIME = /^(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/
const KIND = /^[a-z.-]{1,40}$/
const UNSAFE_URL_CHAR = /[\u0000-\u001F\u007F-\u009F\u00AD\u061C\u180E\u200B-\u200F\u202A-\u202E\u2060-\u206F\uFEFF]/

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null && !Array.isArray(v)
}

function validCalendarDate(v: unknown): v is string {
  if (typeof v !== 'string') return false
  const match = ISO_DATE.exec(v)
  if (!match || Number(match[1]) < 1) return false
  const parsed = new Date(`${v}T00:00:00Z`)
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === v
}

function validIsoTimestamp(v: unknown): v is string {
  if (typeof v !== 'string') return false
  const match = ISO_TIME.exec(v)
  return Boolean(match && validCalendarDate(match[1]) && !Number.isNaN(Date.parse(v)))
}

function validHttpUrl(v: unknown): v is string {
  if (typeof v !== 'string' || !v || v !== v.trim() || UNSAFE_URL_CHAR.test(v)) return false
  try {
    const parsed = new URL(v)
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return false
    if (parsed.username || parsed.password || !parsed.hostname) return false
    if (parsed.hostname.includes('%') || /%25/i.test(v)) return false
    return true
  } catch {
    return false
  }
}

function validReceiptItem(v: unknown): v is { seq: number; kind: string } {
  if (!isObject(v)) return false
  if (typeof v.seq !== 'number' || !Number.isSafeInteger(v.seq) || v.seq <= 0) return false
  if (!validIsoTimestamp(v.at)) return false
  if (typeof v.kind !== 'string' || !KIND.test(v.kind)) return false
  if (v.url !== undefined && !validHttpUrl(v.url)) return false
  return true
}

function validTallyItem(v: unknown): v is { kind: string; count: number } {
  if (!isObject(v)) return false
  if (typeof v.kind !== 'string' || !KIND.test(v.kind)) return false
  return typeof v.count === 'number' && Number.isSafeInteger(v.count) && v.count >= 0
}

function validWindow(v: unknown): boolean {
  if (!isObject(v)) return false
  if (!validIsoTimestamp(v.from) && !validCalendarDate(v.from)) return false
  if (typeof v.count !== 'number' || !Number.isSafeInteger(v.count) || v.count < 0) return false
  return typeof v.complete === 'boolean'
}

function validReceipts(v: unknown): boolean {
  if (!isObject(v)) return false
  if (v.source !== 'live' && v.source !== 'unavailable') return false
  if (v.url !== undefined && !validHttpUrl(v.url)) return false
  if (!Array.isArray(v.latest) || !Array.isArray(v.tally)) return false
  const seenKinds = new Set<string>()
  for (const row of v.tally) {
    if (!validTallyItem(row) || seenKinds.has(row.kind)) return false
    seenKinds.add(row.kind)
  }
  if (v.source === 'live') {
    if (typeof v.head !== 'number' || !Number.isSafeInteger(v.head) || v.head < 0) return false
    const seenSeqs = new Set<number>()
    for (const item of v.latest) {
      if (!validReceiptItem(item) || item.seq > v.head || seenSeqs.has(item.seq)) return false
      seenSeqs.add(item.seq)
    }
    if (v.window !== undefined && !validWindow(v.window)) return false
  } else if (v.head !== undefined || v.window !== undefined || v.latest.length > 0 || v.tally.length > 0) {
    return false
  }
  return true
}

function validStatItem(v: unknown): v is { source: StatSource; metric: string; value: number } {
  if (!isObject(v)) return false
  if (typeof v.source !== 'string' || !Object.hasOwn(STAT_METRICS, v.source)) return false
  const allowed = STAT_METRICS[v.source as StatSource] as readonly string[]
  if (typeof v.metric !== 'string' || !allowed.includes(v.metric)) return false
  return typeof v.value === 'number' && Number.isSafeInteger(v.value) && v.value >= 0
}

function validStats(v: unknown): boolean {
  if (!isObject(v)) return false
  if (v.source !== 'live' && v.source !== 'missing' && v.source !== 'unavailable') return false
  if (v.url !== undefined && !validHttpUrl(v.url)) return false
  if (v.source === 'live') {
    if (!Array.isArray(v.stats)) return false
    const seenMetrics = new Set<string>()
    for (const item of v.stats) {
      if (!validStatItem(item)) return false
      const key = `${item.source}:${item.metric}`
      if (seenMetrics.has(key)) return false
      seenMetrics.add(key)
    }
    if (!validCalendarDate(v.date)) return false
  } else if (v.date !== undefined || v.stats !== undefined) {
    return false
  }
  return true
}

/** The snapshot if it has the expected shape, otherwise undefined. */
export function checkSnapshot(body: unknown): HomeSnapshot | undefined {
  if (!isObject(body) || !validIsoTimestamp(body.generatedAt)) {
    return undefined
  }
  if (!Object.hasOwn(body, 'receipts') || !Object.hasOwn(body, 'stats')) return undefined
  if (!validReceipts(body.receipts) || !validStats(body.stats)) return undefined
  return body as HomeSnapshot
}

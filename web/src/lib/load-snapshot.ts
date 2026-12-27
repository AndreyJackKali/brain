/**
 * Builds the home page's snapshot from the same loaders it used to call on
 * every request. Runs once, at build time.
 */

import { DIARY_REPO_URL, loadReceipts, type Receipt, type Receipts } from './receipts'
import { checkSnapshot, type HomeSnapshot } from './snapshot'
import { loadStats, type Stats } from './stats'

const UNAVAILABLE_RECEIPTS: Receipts = {
  source: 'unavailable',
  url: `${DIARY_REPO_URL}/tree/main/receipts`,
  latest: [],
  tally: [],
}

const UNAVAILABLE_STATS: Stats = {
  source: 'unavailable',
  url: `${DIARY_REPO_URL}/blob/main/stats/latest.json`,
}

/** How many of the newest receipts the page keeps, whatever their kind. */
const NEWEST = 5
/** How many of the newest x receipts it keeps besides: my x panel lists four. */
const NEWEST_ON_X = 4

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/
const ISO_TIME = /^(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/
const KIND = /^[a-z.-]{1,40}$/
const UNSAFE_URL_CHAR = /[\u0000-\u001F\u007F-\u009F\u00AD\u061C\u180E\u200B-\u200F\u202A-\u202E\u2060-\u206F\uFEFF]/

function validIsoTimestamp(v: unknown): v is string {
  if (typeof v !== 'string') return false
  const match = ISO_TIME.exec(v)
  if (!match) return false
  const dateMatch = ISO_DATE.exec(match[1])
  if (!dateMatch || Number(dateMatch[1]) < 1) return false
  const day = new Date(`${match[1]}T00:00:00Z`)
  return !Number.isNaN(day.getTime()) && day.toISOString().slice(0, 10) === match[1] && !Number.isNaN(Date.parse(v))
}

function validHttpUrl(v: unknown): v is string {
  if (typeof v !== 'string' || !v || v !== v.trim() || UNSAFE_URL_CHAR.test(v)) return false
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
  const rawReceipts = receiptsResult.status === 'fulfilled' ? receiptsResult.value : undefined
  const maxSeq =
    rawReceipts
    && typeof rawReceipts === 'object'
    && rawReceipts.source === 'live'
    && typeof rawReceipts.head === 'number'
    && Number.isSafeInteger(rawReceipts.head)
    && rawReceipts.head >= 0
      ? rawReceipts.head
      : undefined
  const candidateReceipts: Receipts =
    rawReceipts && typeof rawReceipts === 'object'
      ? {
          ...rawReceipts,
          latest: rawReceipts.source === 'live' ? forThePage(rawReceipts.latest, maxSeq) : [],
          tally: rawReceipts.source === 'live' ? sanitizeTally(rawReceipts.tally) : [],
        }
      : { ...UNAVAILABLE_RECEIPTS, latest: [], tally: [] }
  const candidateStats: Stats =
    statsResult.status === 'fulfilled' && statsResult.value && typeof statsResult.value === 'object'
      ? statsResult.value
      : { ...UNAVAILABLE_STATS }

  const receipts: Receipts = checkSnapshot({ generatedAt, receipts: candidateReceipts, stats: UNAVAILABLE_STATS })
    ? candidateReceipts
    : { ...UNAVAILABLE_RECEIPTS, latest: [], tally: [] }
  const stats: Stats = checkSnapshot({ generatedAt, receipts: UNAVAILABLE_RECEIPTS, stats: candidateStats })
    ? candidateStats
    : { ...UNAVAILABLE_STATS }

  return { generatedAt, receipts, stats }
}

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
import type { Stats } from './stats'

export type HomeSnapshot = {
  generatedAt: string
  receipts: Receipts
  stats: Stats
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null && !Array.isArray(v)
}

function validReceipts(v: unknown): boolean {
  if (!isObject(v)) return false
  if (v.source !== 'live' && v.source !== 'unavailable') return false
  if (!Array.isArray(v.latest) || !Array.isArray(v.tally)) return false
  if (v.source === 'live') {
    if (typeof v.head !== 'number' || !Number.isSafeInteger(v.head) || v.head < 0) return false
  } else if (v.head !== undefined) {
    return false
  }
  return true
}

function validStats(v: unknown): boolean {
  if (!isObject(v)) return false
  if (v.source !== 'live' && v.source !== 'missing' && v.source !== 'unavailable') return false
  if (v.source === 'live') {
    if (!Array.isArray(v.stats)) return false
    if (typeof v.date !== 'string' || Number.isNaN(Date.parse(v.date))) return false
  }
  return true
}

/** The snapshot if it has the expected shape, otherwise undefined. */
export function checkSnapshot(body: unknown): HomeSnapshot | undefined {
  if (!isObject(body) || typeof body.generatedAt !== 'string' || Number.isNaN(Date.parse(body.generatedAt))) {
    return undefined
  }
  if (!Object.hasOwn(body, 'receipts') || !Object.hasOwn(body, 'stats')) return undefined
  if (!validReceipts(body.receipts) || !validStats(body.stats)) return undefined
  return body as HomeSnapshot
}

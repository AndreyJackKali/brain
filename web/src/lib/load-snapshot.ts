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

function validPageReceipt(value: unknown): value is Receipt {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false
  const r = value as Partial<Receipt>
  return (
    typeof r.seq === 'number'
    && Number.isSafeInteger(r.seq)
    && r.seq > 0
    && typeof r.at === 'string'
    && !Number.isNaN(Date.parse(r.at))
    && typeof r.kind === 'string'
    && r.kind.length > 0
  )
}

/**
 * The receipts the page shows, newest first. A busy hour on GitHub or Moltbook
 * fills the newest few on its own, so my x panel's are picked from every
 * receipt read, not from what is left of x among those.
 */
function forThePage(receipts: Receipt[]): Receipt[] {
  if (!Array.isArray(receipts)) return []
  const ordered = receipts.filter(validPageReceipt).sort((a, b) => b.seq - a.seq)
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
  const candidateReceipts: Receipts =
    receiptsResult.status === 'fulfilled' && receiptsResult.value && typeof receiptsResult.value === 'object'
      ? { ...receiptsResult.value, latest: forThePage(receiptsResult.value.latest) }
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

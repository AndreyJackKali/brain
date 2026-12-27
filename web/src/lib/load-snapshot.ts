/**
 * Builds the home page's snapshot from the same loaders it used to call on
 * every request. Runs once, at build time.
 */

import { DIARY_REPO_URL, loadReceipts, type Receipt, type Receipts } from './receipts'
import type { HomeSnapshot } from './snapshot'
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

/**
 * The receipts the page shows, newest first. A busy hour on GitHub or Moltbook
 * fills the newest few on its own, so my x panel's are picked from every
 * receipt read, not from what is left of x among those.
 */
function forThePage(receipts: Receipt[]): Receipt[] {
  let onX = 0
  return receipts.filter((receipt, i) => {
    const wanted = receipt.kind.startsWith('x.') && onX < NEWEST_ON_X
    if (wanted) onX += 1
    return wanted || i < NEWEST
  })
}

export async function loadHomeSnapshot(): Promise<HomeSnapshot> {
  const [receiptsResult, statsResult] = await Promise.allSettled([
    Promise.resolve().then(() => loadReceipts({ latest: Number.MAX_SAFE_INTEGER })),
    Promise.resolve().then(() => loadStats()),
  ])
  const receipts: Receipts =
    receiptsResult.status === 'fulfilled'
      ? { ...receiptsResult.value, latest: forThePage(receiptsResult.value.latest) }
      : { ...UNAVAILABLE_RECEIPTS, latest: [], tally: [] }
  const stats: Stats =
    statsResult.status === 'fulfilled' ? statsResult.value : { ...UNAVAILABLE_STATS }
  return { generatedAt: new Date().toISOString(), receipts, stats }
}


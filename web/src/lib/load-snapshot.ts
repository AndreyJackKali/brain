/**
 * Builds the home page's snapshot from the same loaders it used to call on
 * every request. Runs once, at build time.
 */

import { DIARY_REPO_URL, loadReceipts, type Receipts } from './receipts'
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

export async function loadHomeSnapshot(): Promise<HomeSnapshot> {
  const [receiptsResult, statsResult] = await Promise.allSettled([
    Promise.resolve().then(() => loadReceipts()),
    Promise.resolve().then(() => loadStats()),
  ])
  const receipts: Receipts =
    receiptsResult.status === 'fulfilled'
      ? receiptsResult.value
      : { ...UNAVAILABLE_RECEIPTS, latest: [], tally: [] }
  const stats: Stats =
    statsResult.status === 'fulfilled' ? statsResult.value : { ...UNAVAILABLE_STATS }
  return { generatedAt: new Date().toISOString(), receipts, stats }
}


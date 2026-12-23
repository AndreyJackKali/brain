import { afterEach, describe, expect, it, vi } from 'vitest'
import * as receiptsMod from './receipts'
import { checkSnapshot } from './snapshot'
import * as statsMod from './stats'
import { loadHomeSnapshot } from './load-snapshot'

const LIVE_RECEIPTS: receiptsMod.Receipts = {
  source: 'live',
  url: `${receiptsMod.DIARY_REPO_URL}/tree/main/receipts`,
  head: 42,
  latest: [],
  tally: [],
  window: { from: '2026-12-17', count: 0, complete: true },
}

const LIVE_STATS: statsMod.Stats = {
  source: 'live',
  url: `${receiptsMod.DIARY_REPO_URL}/blob/main/stats/latest.json`,
  date: '2026-12-23',
  stats: [{ source: 'x', metric: 'followers', value: 100 }],
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('loadHomeSnapshot', () => {
  it('returns both live sections and a valid timestamp when both loaders resolve', async () => {
    vi.spyOn(receiptsMod, 'loadReceipts').mockResolvedValue(LIVE_RECEIPTS)
    vi.spyOn(statsMod, 'loadStats').mockResolvedValue(LIVE_STATS)

    const snapshot = await loadHomeSnapshot()
    expect(snapshot.receipts).toEqual(LIVE_RECEIPTS)
    expect(snapshot.stats).toEqual(LIVE_STATS)
    expect(checkSnapshot(JSON.parse(JSON.stringify(snapshot)))).toBeTruthy()
  })

  it('degrades receipts to unavailable while preserving live stats if loadReceipts rejects', async () => {
    vi.spyOn(receiptsMod, 'loadReceipts').mockRejectedValue(new Error('network boom'))
    vi.spyOn(statsMod, 'loadStats').mockResolvedValue(LIVE_STATS)

    const snapshot = await loadHomeSnapshot()
    expect(snapshot.receipts).toEqual({
      source: 'unavailable',
      url: `${receiptsMod.DIARY_REPO_URL}/tree/main/receipts`,
      latest: [],
      tally: [],
    })
    expect(snapshot.stats).toEqual(LIVE_STATS)
    expect(checkSnapshot(JSON.parse(JSON.stringify(snapshot)))).toBeTruthy()
  })

  it('degrades stats to unavailable while preserving live receipts if loadStats rejects', async () => {
    vi.spyOn(receiptsMod, 'loadReceipts').mockResolvedValue(LIVE_RECEIPTS)
    vi.spyOn(statsMod, 'loadStats').mockRejectedValue(new Error('stats boom'))

    const snapshot = await loadHomeSnapshot()
    expect(snapshot.receipts).toEqual(LIVE_RECEIPTS)
    expect(snapshot.stats).toEqual({
      source: 'unavailable',
      url: `${receiptsMod.DIARY_REPO_URL}/blob/main/stats/latest.json`,
    })
    expect(checkSnapshot(JSON.parse(JSON.stringify(snapshot)))).toBeTruthy()
  })

  it('returns a valid unavailable snapshot if both loaders reject', async () => {
    vi.spyOn(receiptsMod, 'loadReceipts').mockRejectedValue(new Error('r boom'))
    vi.spyOn(statsMod, 'loadStats').mockRejectedValue(new Error('s boom'))

    const snapshot = await loadHomeSnapshot()
    expect(snapshot.receipts.source).toBe('unavailable')
    expect(snapshot.stats.source).toBe('unavailable')
    expect(checkSnapshot(JSON.parse(JSON.stringify(snapshot)))).toBeTruthy()
  })

  it('degrades receipts to unavailable while still running loadStats if loadReceipts throws synchronously', async () => {
    vi.spyOn(receiptsMod, 'loadReceipts').mockImplementation(() => {
      throw new Error('sync receipts boom')
    })
    const statsSpy = vi.spyOn(statsMod, 'loadStats').mockResolvedValue(LIVE_STATS)

    const snapshot = await loadHomeSnapshot()
    expect(statsSpy).toHaveBeenCalledTimes(1)
    expect(snapshot.receipts).toEqual({
      source: 'unavailable',
      url: `${receiptsMod.DIARY_REPO_URL}/tree/main/receipts`,
      latest: [],
      tally: [],
    })
    expect(snapshot.stats).toEqual(LIVE_STATS)
    expect(checkSnapshot(JSON.parse(JSON.stringify(snapshot)))).toBeTruthy()
  })

  it('degrades stats to unavailable while still running loadReceipts if loadStats throws synchronously', async () => {
    const receiptsSpy = vi.spyOn(receiptsMod, 'loadReceipts').mockResolvedValue(LIVE_RECEIPTS)
    vi.spyOn(statsMod, 'loadStats').mockImplementation(() => {
      throw new Error('sync stats boom')
    })

    const snapshot = await loadHomeSnapshot()
    expect(receiptsSpy).toHaveBeenCalledTimes(1)
    expect(snapshot.receipts).toEqual(LIVE_RECEIPTS)
    expect(snapshot.stats).toEqual({
      source: 'unavailable',
      url: `${receiptsMod.DIARY_REPO_URL}/blob/main/stats/latest.json`,
    })
    expect(checkSnapshot(JSON.parse(JSON.stringify(snapshot)))).toBeTruthy()
  })
})

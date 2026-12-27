import { afterEach, describe, expect, it, vi } from 'vitest'
import { loadHomeSnapshot } from './load-snapshot'
import * as receiptsMod from './receipts'
import { checkSnapshot } from './snapshot'
import * as statsMod from './stats'

afterEach(() => vi.restoreAllMocks())

describe('loadHomeSnapshot ordering, seq deduplication, and section isolation', () => {
  it('sorts out-of-order receipts newest-seq-first and drops duplicate seq keys', async () => {
    vi.spyOn(receiptsMod, 'loadReceipts').mockResolvedValue({
      source: 'live',
      url: `${receiptsMod.DIARY_REPO_URL}/tree/main/receipts`,
      head: 12,
      latest: [
        { seq: 8, at: '2026-12-27T01:00:00Z', kind: 'github.push' },
        { seq: 12, at: '2026-12-27T03:00:00Z', kind: 'x.post', url: 'https://x.com/i/status/12' },
        { seq: 12, at: '2026-12-27T03:00:00Z', kind: 'x.post', url: 'https://x.com/i/status/12' },
        { seq: 10, at: '2026-12-27T02:00:00Z', kind: 'x.reply', url: 'https://x.com/i/status/10' },
      ],
      tally: [{ kind: 'x.post', count: 1 }],
    })
    vi.spyOn(statsMod, 'loadStats').mockResolvedValue({
      source: 'missing',
      url: `${receiptsMod.DIARY_REPO_URL}/blob/main/stats/latest.json`,
    })

    const snap = await loadHomeSnapshot()
    expect(snap.receipts.latest.map((r) => r.seq)).toEqual([12, 10, 8])
    expect(checkSnapshot(snap)).toBeDefined()
  })

  it('degrades only a malformed section while preserving the healthy sibling section', async () => {
    vi.spyOn(receiptsMod, 'loadReceipts').mockResolvedValue({
      source: 'live',
      url: `${receiptsMod.DIARY_REPO_URL}/tree/main/receipts`,
      head: -5,
      latest: [],
      tally: [],
    } as unknown as receiptsMod.Receipts)
    const liveStats: statsMod.Stats = {
      source: 'live',
      url: `${receiptsMod.DIARY_REPO_URL}/blob/main/stats/latest.json`,
      date: '2026-12-27',
      stats: [{ source: 'x', metric: 'followers', value: 250 }],
    }
    vi.spyOn(statsMod, 'loadStats').mockResolvedValue(liveStats)

    const snap = await loadHomeSnapshot()
    expect(snap.receipts.source).toBe('unavailable')
    expect(snap.stats).toEqual(liveStats)
    expect(checkSnapshot(snap)).toBeDefined()
  })
})

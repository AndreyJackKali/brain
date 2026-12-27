import { afterEach, describe, expect, it, vi } from 'vitest'
import { loadHomeSnapshot } from './load-snapshot'
import * as receiptsMod from './receipts'
import { checkSnapshot } from './snapshot'
import * as statsMod from './stats'

afterEach(() => vi.restoreAllMocks())

describe('loadHomeSnapshot per-item and tally sanitization', () => {
  it('filters receipts with non-ISO timestamps, bad kinds, unsafe URLs, or seq > head instead of dropping live receipts', async () => {
    vi.spyOn(receiptsMod, 'loadReceipts').mockResolvedValue({
      source: 'live',
      url: `${receiptsMod.DIARY_REPO_URL}/tree/main/receipts`,
      head: 10,
      latest: [
        { seq: 15, at: '2026-12-27T04:00:00Z', kind: 'x.post', url: 'https://x.com/i/status/15' },
        { seq: 10, at: 'Mon, 27 Dec 2026 03:00:00 GMT', kind: 'x.post', url: 'https://x.com/i/status/10' },
        { seq: 9, at: '2026-12-27T02:30:00Z', kind: 'X.POST', url: 'https://x.com/i/status/9' },
        { seq: 8, at: '2026-12-27T02:00:00Z', kind: 'x.post', url: 'javascript:alert(1)' },
        { seq: 7, at: '2026-12-27T01:30:00Z', kind: 'x.reply', url: 'https://x.com/i/status/7' },
        { seq: 6, at: '2026-12-27T01:00:00Z', kind: 'github.push' },
      ],
      tally: [
        { kind: 'x.reply', count: 2 },
        { kind: 'x.reply', count: 3 },
        { kind: 'BAD KIND', count: 4 },
        { kind: 'github.push', count: -1 },
      ] as unknown as receiptsMod.Receipts['tally'],
    })
    vi.spyOn(statsMod, 'loadStats').mockResolvedValue({
      source: 'missing',
      url: `${receiptsMod.DIARY_REPO_URL}/blob/main/stats/latest.json`,
    })

    const snap = await loadHomeSnapshot()
    expect(snap.receipts.source).toBe('live')
    expect(snap.receipts.latest.map((r) => r.seq)).toEqual([8, 7, 6])
    expect(snap.receipts.latest.find((r) => r.seq === 8)?.url).toBeUndefined()
    expect(snap.receipts.tally).toEqual([{ kind: 'x.reply', count: 5 }])
    expect(checkSnapshot(snap)).toBeDefined()
  })
})

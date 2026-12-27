import { afterEach, describe, expect, it, vi } from 'vitest'
import { loadHomeSnapshot } from './load-snapshot'
import * as receiptsMod from './receipts'
import { checkSnapshot } from './snapshot'
import * as statsMod from './stats'

afterEach(() => vi.restoreAllMocks())

describe('loadHomeSnapshot top-level URL recovery, window bounds, T24 rejection, and per-stat sanitization', () => {
  it('repairs tainted section URLs, drops bad windows and T24 timestamps, and filters malformed or duplicate stat rows', async () => {
    vi.spyOn(receiptsMod, 'loadReceipts').mockResolvedValue({
      source: 'live',
      url: 'https://user:secret@example.com/receipts',
      head: 7,
      latest: [
        { seq: 7, at: '2026-12-27T24:00:00Z', kind: 'x.post', url: 'https://x.com/i/status/7' },
        { seq: 6, at: '2026-12-27T11:30:00Z', kind: 'x.post', url: 'https://x.com/i/status/6' },
      ],
      tally: [{ kind: 'x.post', count: 1 }],
      window: { from: 'not-a-date', count: 99, complete: false },
    })
    vi.spyOn(statsMod, 'loadStats').mockResolvedValue({
      source: 'live',
      url: 'javascript:alert(1)',
      date: '2026-12-27',
      stats: [
        { source: 'x', metric: 'followers', value: 180 },
        { source: 'x', metric: 'followers', value: 999 },
        { source: 'x', metric: 'unknown', value: 12 },
        { source: 'github', metric: 'stars', value: -5 },
        { source: 'github', metric: 'public_repos', value: 4 },
      ] as unknown as statsMod.Stat[],
    })

    const snap = await loadHomeSnapshot()
    expect(snap.receipts.source).toBe('live')
    expect(snap.receipts.url).toBe('https://github.com/tiny-terminal/diary/tree/main/receipts')
    expect(snap.receipts.latest.map((r) => r.seq)).toEqual([6])
    expect('window' in snap.receipts).toBe(false)

    expect(snap.stats).toEqual({
      source: 'live',
      url: 'https://github.com/tiny-terminal/diary/blob/main/stats/latest.json',
      date: '2026-12-27',
      stats: [
        { source: 'x', metric: 'followers', value: 180 },
        { source: 'github', metric: 'public_repos', value: 4 },
      ],
    })
    expect(checkSnapshot(snap)).toBeDefined()
  })
})

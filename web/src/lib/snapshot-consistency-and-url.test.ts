import { describe, expect, it } from 'vitest'
import { checkSnapshot } from './snapshot'

const BASE = {
  generatedAt: '2026-12-27T05:00:00.000Z',
  receipts: {
    source: 'live',
    url: 'https://github.com/tiny-terminal/diary/tree/main/receipts',
    head: 5,
    latest: [{ seq: 5, at: '2026-12-27T04:30:00Z', kind: 'x.post', url: 'https://x.com/i/status/123' }],
    tally: [{ kind: 'x.post', count: 5 }],
    window: { from: '2026-12-26T10:00:00Z', count: 5, complete: true },
  },
  stats: {
    source: 'live',
    url: 'https://github.com/tiny-terminal/diary/blob/main/stats/latest.json',
    date: '2026-12-27',
    stats: [{ source: 'x', metric: 'followers', value: 120 }],
  },
}

describe('checkSnapshot consistency, C1/format URL hygiene, and key uniqueness', () => {
  it('rejects C1 controls, Unicode format/bidi characters, and IPv6 zone IDs in snapshot URLs', () => {
    expect(checkSnapshot({ ...BASE, receipts: { ...BASE.receipts, url: 'https://example.com/\u0085receipts' } })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, stats: { ...BASE.stats, url: 'https://example.com/\u202estats' } })).toBeUndefined()
    expect(
      checkSnapshot({
        ...BASE,
        receipts: {
          ...BASE.receipts,
          latest: [{ seq: 5, at: '2026-12-27T04:30:00Z', kind: 'x.post', url: 'http://[::1%25eth0]/status/1' }],
        },
      }),
    ).toBeUndefined()
  })

  it('rejects receipt seq values above head, duplicate receipt seqs, and non-empty unavailable receipt lists', () => {
    expect(
      checkSnapshot({
        ...BASE,
        receipts: {
          ...BASE.receipts,
          head: 4,
          latest: [{ seq: 5, at: '2026-12-27T04:30:00Z', kind: 'x.post' }],
        },
      }),
    ).toBeUndefined()
    expect(
      checkSnapshot({
        ...BASE,
        receipts: {
          ...BASE.receipts,
          latest: [
            { seq: 5, at: '2026-12-27T04:30:00Z', kind: 'x.post' },
            { seq: 5, at: '2026-12-27T04:31:00Z', kind: 'x.reply' },
          ],
        },
      }),
    ).toBeUndefined()
    expect(
      checkSnapshot({
        ...BASE,
        receipts: {
          source: 'unavailable',
          latest: [{ seq: 1, at: '2026-12-27T04:30:00Z', kind: 'x.post' }],
          tally: [],
        },
      }),
    ).toBeUndefined()
  })

  it('rejects duplicate tally kinds and duplicate stat source/metric pairs', () => {
    expect(
      checkSnapshot({
        ...BASE,
        receipts: {
          ...BASE.receipts,
          tally: [
            { kind: 'x.post', count: 2 },
            { kind: 'x.post', count: 3 },
          ],
        },
      }),
    ).toBeUndefined()
    expect(
      checkSnapshot({
        ...BASE,
        stats: {
          ...BASE.stats,
          stats: [
            { source: 'x', metric: 'followers', value: 120 },
            { source: 'x', metric: 'followers', value: 125 },
          ],
        },
      }),
    ).toBeUndefined()
  })
})

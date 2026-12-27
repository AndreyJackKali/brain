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

describe('checkSnapshot strict RFC 3339 timestamps, backslash/filler URL guards, and window/head bounds', () => {
  it('rejects T24:00:00Z rollover and -00:00 offsets that Date.parse accepts', () => {
    expect(checkSnapshot({ ...BASE, generatedAt: '2026-12-27T24:00:00Z' })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, generatedAt: '2026-12-27T12:00:00-00:00' })).toBeUndefined()
    expect(
      checkSnapshot({
        ...BASE,
        receipts: {
          ...BASE.receipts,
          latest: [{ seq: 5, at: '2026-12-27T24:00:00Z', kind: 'x.post' }],
        },
      }),
    ).toBeUndefined()
    expect(
      checkSnapshot({
        ...BASE,
        receipts: {
          ...BASE.receipts,
          window: { from: '2026-12-26T24:00:00Z', count: 5, complete: true },
        },
      }),
    ).toBeUndefined()
  })

  it('rejects unnormalized backslashes, invisible fillers, and lone surrogates in snapshot URLs', () => {
    for (const badUrl of [
      'https://example.com\\receipts',
      'https://example.com/\u3164receipts',
      'https://example.com/\ud800receipts',
    ]) {
      expect(checkSnapshot({ ...BASE, receipts: { ...BASE.receipts, url: badUrl } }), badUrl).toBeUndefined()
      expect(checkSnapshot({ ...BASE, stats: { ...BASE.stats, url: badUrl } }), badUrl).toBeUndefined()
    }
  })

  it('rejects window.count exceeding head and non-empty tally or window when head is 0', () => {
    expect(
      checkSnapshot({
        ...BASE,
        receipts: {
          ...BASE.receipts,
          window: { from: '2026-12-26T10:00:00Z', count: 6, complete: false },
        },
      }),
    ).toBeUndefined()
    expect(
      checkSnapshot({
        ...BASE,
        receipts: {
          source: 'live',
          head: 0,
          latest: [],
          tally: [{ kind: 'x.post', count: 1 }],
        },
      }),
    ).toBeUndefined()
    expect(
      checkSnapshot({
        ...BASE,
        receipts: {
          source: 'live',
          head: 0,
          latest: [],
          tally: [],
          window: { from: '2026-12-26', count: 0, complete: true },
        },
      }),
    ).toBeUndefined()
  })
})

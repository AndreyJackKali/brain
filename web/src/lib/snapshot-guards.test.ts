import { describe, expect, it } from 'vitest'
import { checkSnapshot } from './snapshot'

const BASE = {
  generatedAt: '2026-12-27T05:00:00.000Z',
  receipts: {
    source: 'live',
    url: 'https://github.com/tiny-terminal/diary/tree/main/receipts',
    head: 2,
    latest: [{ seq: 2, at: '2026-12-27T04:30:00Z', kind: 'x.post', url: 'https://x.com/i/status/123' }],
    tally: [{ kind: 'x.post', count: 2 }],
    window: { from: '2026-12-26T10:00:00Z', count: 2, complete: true },
  },
  stats: {
    source: 'live',
    url: 'https://github.com/tiny-terminal/diary/blob/main/stats/latest.json',
    date: '2026-12-27',
    stats: [{ source: 'x', metric: 'followers', value: 120 }],
  },
}

describe('checkSnapshot deep validation guards', () => {
  it('accepts a full snapshot with valid URLs, receipt rows, tally, window, and stats', () => {
    expect(checkSnapshot(BASE)).toEqual(BASE)
  })

  it('rejects non-ISO generatedAt or impossible calendar dates that Date.parse accepts', () => {
    expect(checkSnapshot({ ...BASE, generatedAt: '1' })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, generatedAt: '2026-02-29T12:00:00Z' })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, stats: { ...BASE.stats, date: '1' } })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, stats: { ...BASE.stats, date: '2026-02-29' } })).toBeUndefined()
  })

  it('rejects unsafe javascript: or credentialed URLs on receipts, receipt items, and stats', () => {
    expect(checkSnapshot({ ...BASE, receipts: { ...BASE.receipts, url: 'javascript:alert(1)' } })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, stats: { ...BASE.stats, url: 'https://user:pass@github.com/x' } })).toBeUndefined()
    expect(
      checkSnapshot({
        ...BASE,
        receipts: {
          ...BASE.receipts,
          latest: [{ seq: 2, at: '2026-12-27T04:30:00Z', kind: 'x.post', url: 'javascript:alert(1)' }],
        },
      }),
    ).toBeUndefined()
  })

  it('rejects malformed receipt items, tally rows, window metadata, and disallowed stat metrics', () => {
    expect(checkSnapshot({ ...BASE, receipts: { ...BASE.receipts, latest: ['corrupt'] } })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, receipts: { ...BASE.receipts, tally: [{ kind: 'x.post', count: -1 }] } })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, receipts: { ...BASE.receipts, window: { from: 'bad', count: 1, complete: true } } })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, receipts: { source: 'unavailable', latest: [], tally: [], window: BASE.receipts.window } })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, stats: { ...BASE.stats, stats: [{ source: 'toString', metric: 'followers', value: 1 }] } })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, stats: { ...BASE.stats, stats: [{ source: 'x', metric: 'unknown', value: 1 }] } })).toBeUndefined()
    expect(checkSnapshot({ ...BASE, stats: { source: 'unavailable', stats: [] } })).toBeUndefined()
  })
})

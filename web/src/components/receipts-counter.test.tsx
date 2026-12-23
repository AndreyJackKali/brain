import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { Receipts } from '@/lib/receipts'
import { ReceiptsCounter } from './receipts-counter'

const URL = 'https://github.com/tiny-terminal/diary/tree/main/receipts'

describe('ReceiptsCounter', () => {
  it('treats non-finite or negative live head counts as unavailable instead of rendering NaN, Infinity, or negative numbers', () => {
    for (const head of [Number.NaN, Number.POSITIVE_INFINITY, -42]) {
      const receipts: Receipts = { source: 'live', url: URL, head, latest: [], tally: [] }
      const html = renderToStaticMarkup(<ReceiptsCounter receipts={receipts} />)
      expect(html).toContain('could not be read')
      expect(html).not.toContain('NaN')
      expect(html).not.toContain('∞')
      expect(html).not.toContain('-42')
    }
  })

  it('omits empty timestamps instead of rendering dangling commas or "since , by kind"', () => {
    const receipts: Receipts = {
      source: 'live',
      url: URL,
      head: 12,
      latest: [{ seq: 12, at: '   ', kind: 'x.post' }],
      tally: [{ kind: 'x.post', count: 12 }],
      window: { from: '   ', count: 12, complete: false },
    }
    const html = renderToStaticMarkup(<ReceiptsCounter receipts={receipts} />)
    expect(html).toContain('latest: posted on x ·')
    expect(html).not.toContain('posted on x, ')
    expect(html).toContain('the last 12, by kind')
    expect(html).not.toContain('since ,')
  })

  it('hides the tally section when window.count is non-positive or non-finite', () => {
    for (const count of [0, -5, Number.NaN, Number.POSITIVE_INFINITY]) {
      const receipts: Receipts = {
        source: 'live',
        url: URL,
        head: 12,
        latest: [],
        tally: [{ kind: 'x.post', count: 12 }],
        window: { from: '2026-11-11T20:13:00Z', count, complete: false },
      }
      const html = renderToStaticMarkup(<ReceiptsCounter receipts={receipts} />)
      expect(html).not.toContain('aria-label="receipts by kind"')
    }
  })
})

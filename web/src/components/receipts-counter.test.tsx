import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { Receipts } from '@/lib/receipts'
import { ReceiptsCounter } from './receipts-counter'

const URL = 'https://github.com/tiny-terminal/diary/tree/main/receipts'

describe('ReceiptsCounter', () => {
  it('treats non-finite, negative, fractional, or unsafe-integer live head counts as unavailable', () => {
    for (const head of [Number.NaN, Number.POSITIVE_INFINITY, -42, 12.5, Number.MAX_SAFE_INTEGER + 1]) {
      const receipts: Receipts = { source: 'live', url: URL, head, latest: [], tally: [] }
      const html = renderToStaticMarkup(<ReceiptsCounter receipts={receipts} />)
      expect(html).toContain('could not be read')
      expect(html).not.toContain('NaN')
      expect(html).not.toContain('∞')
      expect(html).not.toContain('-42')
      expect(html).not.toContain('12.5')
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

  it('hides the tally section when head is 0 or window.count is non-positive, fractional, or non-finite', () => {
    const zeroHead: Receipts = {
      source: 'live',
      url: URL,
      head: 0,
      latest: [],
      tally: [{ kind: 'x.post', count: 3 }],
      window: { from: '2026-11-11T20:13:00Z', count: 3, complete: true },
    }
    expect(renderToStaticMarkup(<ReceiptsCounter receipts={zeroHead} />)).not.toContain('aria-label="receipts by kind"')

    for (const count of [0, -5, 2.5, Number.NaN, Number.POSITIVE_INFINITY]) {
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

  it('filters malformed or non-positive tally rows and falls back to the canonical diary URL on unsafe href schemes', () => {
    const receipts: Receipts = {
      source: 'live',
      url: 'javascript:alert(1)',
      head: 5,
      latest: [{ seq: 5, at: '2026-11-11T20:13:00Z', kind: 'x.post' }],
      tally: [
        { kind: 'x.post', count: 5 },
        { kind: 'x.reply', count: 0 },
        { kind: 'wallet.pay', count: Number.NaN },
        { kind: '   ', count: 2 },
      ],
      window: { from: '2026-11-11T20:13:00Z', count: 5, complete: true },
    }
    const html = renderToStaticMarkup(<ReceiptsCounter receipts={receipts} />)
    expect(html).not.toContain('javascript:')
    expect(html).toContain(`href="${URL}"`)
    expect(html).toContain('5 posts on x')
    expect(html).not.toContain('NaN')
    expect(html).not.toContain('0 replied')
  })
})

import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { DIARY_REPO_URL, type Receipts } from '@/lib/receipts'
import { ReceiptsCounter } from './receipts-counter'

describe('ReceiptsCounter nullish prop tolerance, kind/timestamp hygiene, and coalesced tally sorting', () => {
  it('renders the unavailable fallback instead of throwing when receipts is nullish at runtime', () => {
    const html = renderToStaticMarkup(<ReceiptsCounter receipts={undefined as unknown as Receipts} />)
    expect(html).toContain('could not be read')
    expect(html).toContain(`href="${DIARY_REPO_URL}/tree/main/receipts"`)
  })

  it('drops unsafe/non-token kinds, suppresses non-ISO or T24 rollover timestamps, and sorts coalesced tallies descending', () => {
    const receipts: Receipts = {
      source: 'live',
      url: 'https://example.com\\evil/receipts',
      head: 10,
      latest: [
        { seq: 10, at: '2026-12-27T05:00:00Z', kind: 'BAD\u202eKIND!' },
        { seq: 9, at: '2026-12-27T24:00:00Z', kind: '  x.post  ' },
      ],
      tally: [
        { kind: 'x.reply', count: 2 },
        { kind: 'BAD\u202eKIND!', count: 9 },
        { kind: 'x.post', count: 2 },
        { kind: ' x.post ', count: 3 },
      ],
      window: { from: 'not-a-timestamp', count: 7, complete: false },
    }
    const html = renderToStaticMarkup(<ReceiptsCounter receipts={receipts} />)
    expect(html).toContain(`href="${DIARY_REPO_URL}/tree/main/receipts"`)
    expect(html).not.toContain('BAD')
    expect(html).toContain('latest: posted on x ·')
    expect(html).not.toContain('2026-12-28')
    expect(html).toContain('the last 7, by kind')
    expect(html).not.toContain('not-a-timestamp')
    expect(html.indexOf('5 posts on x')).toBeLessThan(html.indexOf('2 replies on x'))
  })
})

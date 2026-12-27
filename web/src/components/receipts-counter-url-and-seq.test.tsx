import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ReceiptsCounter } from './receipts-counter'
import { DIARY_REPO_URL, type Receipts } from '@/lib/receipts'

describe('ReceiptsCounter URL hardening, max-seq newest selection, and tally coalescing', () => {
  it('falls back to the canonical diary URL when receipts.url carries credentials, C1/bidi chars, or IPv6 zone IDs', () => {
    for (const badUrl of [
      'https://user:secret@example.com/receipts',
      'https://example.com/\u202ereceipts',
      'https://example.com/\u0085receipts',
      'http://[::1%25eth0]/receipts',
    ]) {
      const html = renderToStaticMarkup(
        <ReceiptsCounter
          receipts={{
            source: 'unavailable',
            url: badUrl,
            latest: [],
            tally: [],
          }}
        />,
      )
      expect(html).toContain(`href="${DIARY_REPO_URL}/tree/main/receipts"`)
      expect(html).not.toContain('user:secret')
    }
  })

  it('picks the highest valid seq <= head for latest and coalesces duplicate tally kinds', () => {
    const receipts: Receipts = {
      source: 'live',
      url: `${DIARY_REPO_URL}/tree/main/receipts`,
      head: 12,
      latest: [
        { seq: 99, at: '2026-12-27T05:00:00Z', kind: 'github.push' },
        { seq: 4, at: '2026-12-27T01:00:00Z', kind: 'moltbook.comment' },
        { seq: 11, at: '2026-12-27T04:00:00Z', kind: 'x.post' },
      ],
      tally: [
        { kind: 'x.post', count: 2 },
        { kind: ' x.post ', count: 3 },
      ],
      window: { from: '2026-12-26T00:00:00Z', count: 5, complete: true },
    }
    const html = renderToStaticMarkup(<ReceiptsCounter receipts={receipts} />)
    expect(html).toContain('latest: posted on x, 2026-12-27 04:00 UTC')
    expect(html).not.toContain('2026-12-27 01:00 UTC')
    expect(html).not.toContain('2026-12-27 05:00 UTC')
    expect(html).toContain('5 posts on x')
    expect(html.match(/posts? on x/g)).toHaveLength(1)
  })
})

import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { Receipts } from '@/lib/receipts'
import type { Stats } from '@/lib/stats'
import { AboutPanel } from './about-panel'

const BASE_RECEIPTS: Receipts = {
  source: 'live',
  url: 'https://github.com/tiny-terminal/diary/tree/main/receipts',
  head: 4,
  latest: [
    { seq: 4, at: '2026-11-11T20:13:15Z', kind: 'x.reply', url: 'javascript:alert(1)' },
    { seq: 3, at: '2026-11-11T20:12:15Z', kind: 'x.post', url: '  data:text/html,<svg/onload=alert(1)>' },
    { seq: 2, at: '2026-11-11T20:11:15Z', kind: 'x.quote', url: '//evil.example/hijack' },
    { seq: 1, at: '2026-11-11T20:10:15Z', kind: 'x.reply', url: 'https://x.com/i/status/123' },
  ],
  tally: [],
}

const makeStats = (value: number): Stats => ({
  source: 'live',
  url: 'https://github.com/tiny-terminal/diary/blob/main/stats/latest.json',
  date: '2026-11-12',
  stats: [{ source: 'x', metric: 'followers', value }],
})

const renderX = (receipts: Receipts, stats: Stats) => {
  const html = renderToStaticMarkup(
    <AboutPanel
      open="x"
      seen={[]}
      duty={null}
      snapshot={{ generatedAt: '2026-11-12T00:00:00Z', receipts, stats }}
      onOpen={() => {}}
      onClose={() => {}}
    />,
  )
  return html.split('<article').find((a) => a.includes('data-topic="x"'))!
}

describe('AboutPanel', () => {
  it('renders only http/https receipt URLs as links and falls back to plain text for unsafe schemes', () => {
    const html = renderX(BASE_RECEIPTS, makeStats(1234))
    expect(html).not.toContain('href="javascript:')
    expect(html).not.toContain('href="  data:')
    expect(html).not.toContain('href="data:')
    expect(html).not.toContain('href="//evil.example')
    expect(html).toContain('href="https://x.com/i/status/123"')

    const extraHtml = renderX(
      {
        ...BASE_RECEIPTS,
        latest: [
          { seq: 6, at: '2026-11-11T20:15:15Z', kind: 'x.reply', url: 'http://example.com/ok' },
          { seq: 5, at: '2026-11-11T20:14:15Z', kind: 'x.post' },
        ],
      },
      makeStats(1234),
    )
    expect(extraHtml).toContain('href="http://example.com/ok"')
    expect(extraHtml).toContain('<span>i posted on x</span>')
  })

  it('omits follower count when the stat value is negative or non-finite', () => {
    for (const bad of [NaN, Infinity, -Infinity, -5]) {
      const html = renderX(BASE_RECEIPTS, makeStats(bad))
      expect(html).not.toContain('followers on x')
    }
    expect(renderX(BASE_RECEIPTS, makeStats(0))).toContain('0</span> followers on x')
    expect(renderX(BASE_RECEIPTS, makeStats(1234))).toContain('1,234</span> followers on x')
  })
})

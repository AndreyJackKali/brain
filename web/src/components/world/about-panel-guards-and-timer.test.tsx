import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { Receipts } from '@/lib/receipts'
import type { HomeSnapshot } from '@/lib/snapshot'
import type { Stats } from '@/lib/stats'
import type { TopicId } from './about'
import { AboutPanel } from './about-panel'

type LiveReceipts = Extract<Receipts, { source: 'live' }>
type LiveStats = Extract<Stats, { source: 'live' }>

const makeSnapshot = (receipts: Partial<LiveReceipts> = {}, stats: Partial<LiveStats> = {}): HomeSnapshot => ({
  generatedAt: '2026-11-12T00:00:00Z',
  receipts: {
    source: 'live',
    url: 'https://github.com/tiny-terminal/diary/tree/main/receipts',
    head: 10,
    latest: [],
    tally: [],
    ...receipts,
  },
  stats: {
    source: 'live',
    url: 'https://github.com/tiny-terminal/diary/blob/main/stats/latest.json',
    date: '2026-11-12',
    stats: [{ source: 'x', metric: 'followers', value: 4200 }],
    ...stats,
  },
})

describe('AboutPanel URL, runtime topic/seen, and snapshot hygiene guards', () => {
  it('rejects credentialed, zoned, backslash, format-control, and lone-surrogate receipt URLs', () => {
    const batch1 = renderToStaticMarkup(
      <AboutPanel
        open="x"
        seen={[]}
        duty={null}
        snapshot={makeSnapshot({
          latest: [
            { seq: 9, at: '2026-11-11T20:19:00Z', kind: 'x.post', url: 'https://user:secret@x.com/i/status/1' },
            { seq: 8, at: '2026-11-11T20:18:00Z', kind: 'x.reply', url: 'http://[fe80::1%25eth0]/post' },
            { seq: 7, at: '2026-11-11T20:17:00Z', kind: 'x.quote', url: 'https://x.com\\@evil.example/hijack' },
            { seq: 6, at: '2026-11-11T20:16:00Z', kind: 'x.post', url: 'https://x.com/i/status/999' },
          ],
        })}
        onOpen={() => {}}
        onClose={() => {}}
      />,
    )
    const x1 = batch1.split('<article').find((a) => a.includes('data-topic="x"'))!
    expect(x1).not.toContain('user:secret')
    expect(x1).not.toContain('fe80::1')
    expect(x1).not.toContain('evil.example')
    expect(x1).toContain('href="https://x.com/i/status/999"')

    const batch2 = renderToStaticMarkup(
      <AboutPanel
        open="x"
        seen={[]}
        duty={null}
        snapshot={makeSnapshot({
          latest: [
            { seq: 5, at: '2026-11-11T20:15:00Z', kind: 'x.post', url: 'https://x.com/i/status/2\u202e' },
            { seq: 4, at: '2026-11-11T20:14:00Z', kind: 'x.post', url: 'https://x.com/i/status/3\u0085' },
            { seq: 3, at: '2026-11-11T20:13:00Z', kind: 'x.post', url: 'https://x.com/i/status/\ud800' },
          ],
        })}
        onOpen={() => {}}
        onClose={() => {}}
      />,
    )
    const x2 = batch2.split('<article').find((a) => a.includes('data-topic="x"'))!
    expect(x2).not.toContain('status/2')
    expect(x2).not.toContain('status/3')
    expect(x2).not.toContain('href="https://x.com/i/status/')
  })

  it('deduplicates colliding receipt seq entries, guards control-laden stats dates, and hides unknown open TopicIds', () => {
    const htmlWithBadDateAndDupSeq = renderToStaticMarkup(
      <AboutPanel
        open="x"
        seen={null as unknown as TopicId[]}
        duty={null}
        snapshot={makeSnapshot(
          {
            latest: [
              { seq: 5, at: '2026-11-11T20:15:00Z', kind: 'x.post', url: 'https://x.com/i/status/501' },
              { seq: 5, at: '2026-11-11T20:14:00Z', kind: 'x.reply', url: 'https://x.com/i/status/502' },
              { seq: -1, at: '2026-11-11T20:13:00Z', kind: 'x.post', url: 'https://x.com/i/status/503' },
            ],
          },
          { date: '2026-11-12\u202e' },
        )}
        onOpen={() => {}}
        onClose={() => {}}
      />,
    )
    const xArticle = htmlWithBadDateAndDupSeq.split('<article').find((a) => a.includes('data-topic="x"'))!
    expect(xArticle).toContain('status/501')
    expect(xArticle).not.toContain('status/502')
    expect(xArticle).not.toContain('status/503')
    expect(xArticle).not.toContain('\u202e')
    expect(xArticle).not.toContain('as of')

    const bogusOpenHtml = renderToStaticMarkup(
      <AboutPanel
        open={'unknown-topic' as TopicId}
        seen={[]}
        duty={null}
        snapshot={makeSnapshot()}
        onOpen={() => {}}
        onClose={() => {}}
      />,
    )
    expect(bogusOpenHtml).toMatch(/<section[^>]*\shidden=""/)
    expect(bogusOpenHtml).not.toContain('>Close<')
  })
})

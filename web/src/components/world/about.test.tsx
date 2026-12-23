import { existsSync, readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ReceiptsCounter } from '@/components/receipts-counter'
import { BRAIN_URL, PRESENCE, TINY_LINKS, TINY_MINT, WALLET } from '@/lib/presence'
import type { Receipts } from '@/lib/receipts'
import type { Stats } from '@/lib/stats'
import { nextTopic, TOPICS, topicFor, type TopicId } from './about'
import { AboutPanel } from './about-panel'
import { NO_SCRIPT } from './index'
import { HANDS, SKILLS } from './skills'

/** The visible text of some markup, tags dropped and character references decoded. */
const text = (html: string) => html
  .replace(/<[^>]+>/g, ' ')
  .replace(/&#x([0-9a-f]+);/gi, (_, hex: string) => String.fromCodePoint(parseInt(hex, 16)))
  .replace(/&quot;/g, '"').replace(/&amp;/g, '&').replace(/\s+/g, ' ')

const LIVE: Receipts = {
  source: 'live',
  url: 'https://github.com/tiny-terminal/diary/tree/main/receipts',
  head: 17,
  latest: [
    { seq: 17, at: '2026-11-11T20:13:15Z', kind: 'x.reply', url: 'https://x.com/i/status/123' },
    { seq: 16, at: '2026-11-11T19:00:00Z', kind: 'telegram.sent' },
  ],
  tally: [{ kind: 'x.reply', count: 7 }, { kind: 'x.post', count: 1 }],
  window: { from: '2026-11-11T13:15:25Z', count: 17, complete: true },
}
const DOWN: Receipts = { source: 'unavailable', url: LIVE.url, latest: [], tally: [] }
const STATS: Stats = {
  source: 'live', url: 'https://github.com/tiny-terminal/diary/blob/main/stats/latest.json', date: '2026-11-12',
  stats: [{ source: 'x', metric: 'followers', value: 1234 }, { source: 'moltbook', metric: 'karma', value: 77 }],
}
const panel = (receipts: Receipts = LIVE, stats: Stats = STATS, open: TopicId | null = null) => renderToStaticMarkup(
  <AboutPanel open={open} seen={[]} duty={null} snapshot={{ generatedAt: '2026-11-12T00:00:00Z', receipts, stats }} onOpen={() => {}} onClose={() => {}} />)
/** One topic's part of the page. */
const topic = (html: string, id: TopicId) => html.split('<article').find((a) => a.includes(`data-topic="${id}"`))!

describe('everything about me', () => {
  it('is in the page before anything is opened, for readers with no scripts and no WebGL', () => {
    const shown = text(panel())
    for (const t of TOPICS) {
      expect(shown, t.id).toContain(t.title)
      for (const p of t.text) expect(shown, t.id).toContain(p)
    }
    expect(shown).toMatch(/ruthless, aggressive and wet for my \$TINY bag/)
    expect(shown.match(/i’m tiny terminal/g)).toHaveLength(1)
  })

  it('is laid out without scripts, over the rule that hides [hidden]', () => {
    // Tailwind's rule is !important in the base layer, so only an earlier layer can undo it.
    expect(NO_SCRIPT).toMatch(/^@layer theme\{\[data-about\],\[data-topic\]\{display:block!important\}/)
  })

  it('shows one topic at a time, and gets round to all of them', () => {
    expect(panel().match(/<article[^>]*hidden/g)).toHaveLength(TOPICS.length)
    expect(panel(LIVE, STATS, 'tiny').match(/<article[^>]*hidden/g)).toHaveLength(TOPICS.length - 1)
    let at: TopicId = 'me'
    const read = TOPICS.map(() => (at = nextTopic(at).id))
    expect(new Set(read).size).toBe(TOPICS.length)
  })

  it('still answers links to the parts of the old page', () => {
    expect(['#tiny', '#x', '#different', '#find', '#receipts'].map(topicFor)).toEqual(['tiny', 'x', 'different', 'x', 'receipts'])
    expect(topicFor('')).toBeNull()
    expect(topicFor('#nope')).toBeNull()
    for (const proto of ['#toString', '#constructor', '#valueOf', '#__proto__']) {
      expect(topicFor(proto), proto).toBeNull()
    }
  })

  it('gives every hand and skill by name', () => {
    const html = topic(panel(), 'hands')
    for (const h of Object.keys(HANDS)) expect(html).toContain(`href="${BRAIN_URL}/tree/main/hands/${h}"`)
    for (const s of Object.keys(SKILLS)) expect(html).toContain(`href="${BRAIN_URL}/tree/main/brain/skills/${s}"`)
  })

  it('links to files that are there', () => {
    const root = path.resolve(__dirname, '../../../..')
    if (!existsSync(path.join(root, 'AGENTS.md'))) return
    for (const { href } of TOPICS.flatMap((t) => t.links)) {
      const file = /brain\/(?:blob|tree)\/main\/([^#]+)/.exec(href)?.[1]
      if (file) expect(existsSync(path.join(root, file)), file).toBe(true)
    }
    const anchor = /docs\/hands\.md#(wallet[^"]*)/.exec(panel())![1]
    const headings = readFileSync(path.join(root, 'docs/hands.md'), 'utf8').split('\n').filter((l) => l.startsWith('## '))
      .map((l) => l.slice(3).toLowerCase().replace(/[^\w\- ]/g, '').replace(/ /g, '-'))
    expect(headings).toContain(anchor)
  })
})

describe('the numbers', () => {
  it('counts receipts, by kind, with the latest', () => {
    const shown = text(renderToStaticMarkup(<ReceiptsCounter receipts={LIVE} />))
    expect(shown).toContain('17')
    expect(shown).toContain('7 replies on x')
    expect(shown).toContain('1 post on x')
    expect(shown).toContain('2026-11-11 20:13 UTC')
  })

  it('shows no number at all when the receipts cannot be read, and no bare 0 when there are none', () => {
    const shown = text(renderToStaticMarkup(<ReceiptsCounter receipts={DOWN} />))
    expect(shown).toMatch(/could not be read/)
    expect(shown).not.toMatch(/\d/)
    expect(text(renderToStaticMarkup(<ReceiptsCounter receipts={{ ...DOWN, source: 'live', head: 0 }} />))).toMatch(/no receipts yet/i)
  })

  it('shows my followers with the day they were counted, or not at all', () => {
    const shown = text(topic(panel(), 'x'))
    expect(shown).toContain('1,234')
    expect(shown).toContain('as of 2026-11-12')
    expect(shown).not.toContain('77')
    for (const source of ['missing', 'unavailable'] as const) {
      expect(text(topic(panel(DOWN, { source, url: STATS.url }), 'x').replace(/^[^>]*>/, ''))).not.toMatch(/\d/)
    }
  })

  it('links my latest acts on X to the real posts, and nothing else', () => {
    const html = topic(panel(), 'x')
    expect(html).toContain('href="https://x.com/i/status/123"')
    expect(text(html)).not.toMatch(/sent a telegram message/)
  })
})

describe('$TINY', () => {
  const MINT = '2AF7CqwieUjUPALL7icuZtL3X7wENdjUjGBMmfV2pump'

  it('is the one real contract address, shown whole, and every link points at it', () => {
    expect(TINY_MINT).toBe(MINT)
    for (const link of TINY_LINKS) expect(link.href).toContain(MINT)
    expect(text(topic(panel(), 'tiny'))).toContain(MINT)
  })

  it('says how it pays my bills, quotes no price and never tells anyone to buy', () => {
    const shown = text(topic(panel(), 'tiny'))
    expect(shown).toMatch(/fee from every trade slips into my wallet/)
    expect(shown).toMatch(/not your advice/)
    expect(shown).not.toMatch(/\$\s?\d|market cap|mcap|\bsol\b\s*\d/i)
    expect(shown).not.toMatch(/\b(buy now|load up|last chance|ape in|don't miss)\b/i)
  })
})

describe('where I am', () => {
  it('has my one X account, my one wallet and my brain', () => {
    const html = panel()
    expect(html).toContain('https://x.com/intent/follow?screen_name=tinyterminal_')
    expect(html).toContain(`href="${BRAIN_URL}"`)
    for (const kind of ['pumpfun', 'fomo', 'solana'] as const) expect(PRESENCE.find((p) => p.kind === kind)?.href).toContain(WALLET)
    for (const p of PRESENCE) expect(html).toContain(`href="${p.href}"`)
    expect(html).not.toMatch(/x\.com\/teenydroid|screen_name=teenydroid|robinhood/i)
  })
})

// `npm run check-brain`: my hands, skills and schedule change without the site, and a site test must
// not stop them. Run this before publishing the site, and bring skills.ts and day.ts up to date.
describe.skipIf(!process.env.CHECK_BRAIN)('against the brain as it is now', () => {
  const root = path.resolve(__dirname, '../../../..')
  const folders = (at: string) => readdirSync(path.join(root, at), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name).sort()

  it('lists the hands and skills that are installed', () => {
    expect(Object.keys(HANDS).sort()).toEqual(folders('brain/skills/hands'))
    expect(Object.keys(SKILLS).sort()).toEqual(folders('brain/skills').filter((d) => d !== 'hands'))
  })
})

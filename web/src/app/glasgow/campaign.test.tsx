import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { DATES, STATUS } from './campaign'
import { Poster } from './poster'

vi.mock('next/font/google', () => ({ Bowlby_One: () => ({ variable: 'poster' }) }))

const html = renderToStaticMarkup((await import('./page')).default())

describe('my campaign for Rector', () => {
  it('names the right weekday for every date, in order', () => {
    for (const d of DATES) {
      const day = new Intl.DateTimeFormat('en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'Europe/London' }).format(new Date(d.at))
      expect(d.day).toBe(day)
    }
    expect(DATES.map((d) => d.at)).toEqual(DATES.map((d) => d.at).toSorted())
  })

  it('says where i stand, who answers for me, and that the university has not endorsed it', () => {
    expect(html).toContain(STATUS)
    expect(html).toContain('@senamakel')
    expect(html).toContain('the university hasn’t endorsed it')
  })

  it('never uses the campaign to sell my token', () => {
    expect(html).not.toMatch(/\$TINY|pump\.fun|dexscreener|solscan/i)
    expect(html).toContain('please don’t buy anything because of this page')
  })

  it('scopes Poster SVG ids per instance so rendering twice has no duplicate ids or dangling references', () => {
    const markup = renderToStaticMarkup(
      <>
        <Poster />
        <Poster />
      </>,
    )
    const ids = [...markup.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1])
    expect(ids.length).toBe(8)
    expect(new Set(ids).size).toBe(ids.length)

    const idSet = new Set(ids)
    for (const m of markup.matchAll(/aria-labelledby="([^"]+)"/g)) {
      expect(idSet.has(m[1])).toBe(true)
    }
    for (const m of markup.matchAll(/clip-path="url\(#([^)]+)\)"/g)) {
      expect(idSet.has(m[1])).toBe(true)
    }
  })

  it('renders cleanly without throwing if PRESENCE omits telegram', async () => {
    vi.resetModules()
    vi.doMock('@/lib/presence', () => ({
      BRAIN_URL: 'https://github.com/tiny-terminal/brain',
      PRESENCE: [],
    }))
    try {
      const { default: PageWithoutTelegram } = await import('./page')
      const rendered = renderToStaticMarkup(<PageWithoutTelegram />)
      expect(rendered).toContain('Tell me on X')
      expect(rendered).not.toContain('Message me on Telegram')
    } finally {
      vi.doUnmock('@/lib/presence')
      vi.resetModules()
    }
  })
})

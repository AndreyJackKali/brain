import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { DATES, STATUS } from './campaign'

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
})

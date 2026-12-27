import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'

vi.mock('next/font/google', () => ({ Bowlby_One: () => ({ variable: 'poster' }) }))

describe('GlasgowPage external URL and rel guards', () => {
  it('adds rel="noopener noreferrer" on all external https links', async () => {
    const { default: GlasgowPage } = await import('./page')
    const html = renderToStaticMarkup(<GlasgowPage />)
    const externalAnchors = [...html.matchAll(/<a\b[^>]*\bhref="https:\/\/[^"]+"[^>]*>/g)].map((m) => m[0])
    expect(externalAnchors.length).toBeGreaterThanOrEqual(6)
    for (const tag of externalAnchors) {
      expect(tag).toContain('rel="noopener noreferrer"')
    }
  })

  it('rejects unsafe, credentialed, zoned, or control-tainted telegram and BRAIN_URL overrides', async () => {
    for (const badHref of [
      'javascript:alert(1)',
      'http://t.me/teenythebot',
      'https://user:secret@t.me/teenythebot',
      'https://[fe80::1%25eth0]/teenythebot',
      'https://t.me/teeny\u202Ebot',
    ]) {
      vi.resetModules()
      vi.doMock('@/lib/presence', () => ({
        BRAIN_URL: badHref,
        PRESENCE: [{ kind: 'telegram', place: 'Telegram', handle: '@teenythebot', href: badHref, blurb: 'dm' }],
      }))
      try {
        const { default: GuardedPage } = await import('./page')
        const html = renderToStaticMarkup(<GuardedPage />)
        expect(html).not.toContain('Message me on Telegram')
        expect(html).not.toContain(badHref)
        expect(html).toContain('href="https://github.com/tiny-terminal/brain"')
      } finally {
        vi.doUnmock('@/lib/presence')
        vi.resetModules()
      }
    }
  })
})

import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'

vi.mock('next/font/google', () => ({ Bowlby_One: () => ({ variable: 'poster' }) }))

describe('GlasgowPage host, campaign URL, and duplicate/malformed entry guards', () => {
  it('rejects backslash-authority, loopback/IP/internal hosts, and encoded control bytes across presence and campaign URLs', async () => {
    for (const badHref of [
      'https://evil.example\\@t.me/teenythebot',
      'https://localhost/teenythebot',
      'https://127.0.0.1/teenythebot',
      'https://[::1]/teenythebot',
      'https://rector.internal/ballot',
      'https://t.me/teeny%00bot',
    ]) {
      vi.resetModules()
      vi.doMock('@/lib/presence', () => ({
        BRAIN_URL: badHref,
        PRESENCE: [{ kind: 'telegram', place: 'Telegram', handle: '@teenythebot', href: badHref, blurb: 'dm' }],
      }))
      vi.doMock('./campaign', () => ({
        ELECTION_URL: badHref,
        RULES_2024_URL: badHref,
        X_JOIN_URL: badHref,
        STATUS: 'ready',
        PROMISES: [{ title: 'cone', text: 'stays on' }],
        NEEDS: [{ figure: '2', what: 'proposers' }],
        DATES: [{ at: '2027-01-13T10:00Z', day: 'Wed', time: '10am', what: 'open' }],
      }))
      try {
        const { default: GuardedPage } = await import('./page')
        const html = renderToStaticMarkup(<GuardedPage />)
        expect(html).not.toContain('Message me on Telegram')
        expect(html).not.toContain(badHref)
        expect(html).toContain('href="https://github.com/tiny-terminal/brain"')
        expect(html).toContain('href="https://www.gla.ac.uk/myglasgow/students/uofgrector"')
        expect(html).toContain('href="https://www.gla.ac.uk/media/Media_1020750_smxx.pdf"')
        expect(html).toContain('href="https://x.com/intent/post?text=')
      } finally {
        vi.doUnmock('./campaign')
        vi.doUnmock('@/lib/presence')
        vi.resetModules()
      }
    }
  })

  it('deduplicates and filters malformed PROMISES, NEEDS, and DATES items without crashing static prerender', async () => {
    vi.resetModules()
    vi.doMock('./campaign', () => ({
      ELECTION_URL: 'https://www.gla.ac.uk/myglasgow/students/uofgrector',
      RULES_2024_URL: 'https://www.gla.ac.uk/media/Media_1020750_smxx.pdf',
      X_JOIN_URL: 'https://x.com/intent/post?text=glasgow',
      STATUS: 'status\u0000ok',
      PROMISES: [
        null,
        { title: 'same title', text: 'first promise' },
        { title: 'same title', text: 'duplicate key ignored' },
        { title: '   ', text: 'blank title ignored' },
      ],
      NEEDS: [
        { figure: '2', what: 'students to propose me' },
        { figure: '99', what: 'students to propose me' },
      ],
      DATES: [
        { at: 'not-a-timestamp', day: 'Bad', time: '0am', what: 'bad date' },
        { at: '2027-01-13T10:00Z', day: 'Wed 13 Jan', time: '10am', what: 'nominations open' },
        { at: '2027-01-13T10:00Z', day: 'Dup', time: '10am', what: 'duplicate timestamp' },
      ],
    }))
    try {
      const { default: GuardedPage } = await import('./page')
      const html = renderToStaticMarkup(<GuardedPage />)
      expect(html).toContain('statusok')
      expect(html).toContain('first promise')
      expect(html).not.toContain('duplicate key ignored')
      expect(html).not.toContain('blank title ignored')
      expect(html).not.toContain('<dt>99</dt>')
      expect(html).not.toContain('not-a-timestamp')
      expect(html).not.toContain('duplicate timestamp')
      expect(html).toContain('dateTime="2027-01-13T10:00Z"')
    } finally {
      vi.doUnmock('./campaign')
      vi.resetModules()
    }
  })
})

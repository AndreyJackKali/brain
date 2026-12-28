import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { PresenceKind } from '@/lib/presence'
import { CodeIcon, GitHubIcon, PresenceIcon, SolanaIcon, TelegramIcon, XIcon } from './brand'

describe('brand invisible format-char, aria-labelledby token, and focusable guards', () => {
  it('treats invisible format, control, bidi, or lone-surrogate-only labels as decorative and sets focusable="false"', () => {
    for (const invisible of ['\u200B\u2060\uFEFF', '\u0000\u0007\u0085', '\u202E\u2066', '\uD800', ' \u200D ']) {
      for (const Icon of [XIcon, TelegramIcon, SolanaIcon, CodeIcon]) {
        const html = renderToStaticMarkup(<Icon aria-label={invisible} />)
        expect(html).toContain('aria-hidden="true"')
        expect(html).toContain('focusable="false"')
        expect(html).not.toContain('aria-label=')
        expect(html).not.toContain('role="img"')
      }
    }
  })

  it('scrubs embedded controls from visible aria-label, deduplicates valid aria-labelledby IDs, and normalizes blank role', () => {
    const labeled = renderToStaticMarkup(
      <GitHubIcon aria-label={'Source\u200B\u0007  \t code'} role="   " />,
    )
    expect(labeled).toContain('aria-label="Source code"')
    expect(labeled).toContain('role="img"')
    expect(labeled).not.toContain('aria-hidden=')

    const byIds = renderToStaticMarkup(
      <XIcon aria-labelledby={'  nav-x   bad\u202Eid   nav-x  title-x  '} />,
    )
    expect(byIds).toContain('aria-labelledby="nav-x title-x"')
    expect(byIds).toContain('role="img"')

    const allBadIds = renderToStaticMarkup(<XIcon aria-labelledby={'\u200Bbad \u0000id'} />)
    expect(allBadIds).toContain('aria-hidden="true"')
    expect(allBadIds).not.toContain('aria-labelledby=')
  })

  it('strips zero-width format characters around PresenceIcon kind tokens', () => {
    const html = renderToStaticMarkup(
      <PresenceIcon kind={'\u200BTelegram\u2060' as PresenceKind} />,
    )
    expect(html).toContain('<svg')
    expect(html).toContain('focusable="false"')
  })
})

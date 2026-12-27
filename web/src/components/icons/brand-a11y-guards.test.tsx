import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { PresenceKind } from '@/lib/presence'
import { FomoIcon, GitHubIcon, PresenceIcon, XIcon } from './brand'

describe('brand icon a11y and kind guards', () => {
  it('treats whitespace-only aria-label or aria-labelledby as decorative and strips blank label attributes', () => {
    for (const Icon of [XIcon, GitHubIcon, FomoIcon]) {
      const blankLabel = renderToStaticMarkup(<Icon aria-label="   " />)
      expect(blankLabel).toContain('aria-hidden="true"')
      expect(blankLabel).not.toContain('aria-label=')

      const blankLabelledBy = renderToStaticMarkup(<Icon aria-labelledby={' \t\n '} />)
      expect(blankLabelledBy).toContain('aria-hidden="true"')
      expect(blankLabelledBy).not.toContain('aria-labelledby=')
    }
  })

  it('preserves decorative aria-hidden="true" when aria-hidden={undefined} is forwarded and sets role="img" on labeled icons', () => {
    const forwardedUndefined = renderToStaticMarkup(<XIcon aria-hidden={undefined} />)
    expect(forwardedUndefined).toContain('aria-hidden="true"')

    const labeled = renderToStaticMarkup(<GitHubIcon aria-label="  Source repository  " />)
    expect(labeled).toContain('aria-label="Source repository"')
    expect(labeled).toContain('role="img"')
    expect(labeled).not.toContain('aria-hidden=')
  })

  it('normalizes trimmed/cased PresenceIcon kind strings and ignores non-string runtime values safely', () => {
    expect(renderToStaticMarkup(<PresenceIcon kind={' GitHub ' as PresenceKind} />)).toContain('<svg')
    expect(renderToStaticMarkup(<PresenceIcon kind={'X' as PresenceKind} />)).toContain('<svg')
    for (const nonString of [undefined, null, 42, Symbol('x')]) {
      expect(renderToStaticMarkup(<PresenceIcon kind={nonString as unknown as PresenceKind} />)).toBe('')
    }
  })
})

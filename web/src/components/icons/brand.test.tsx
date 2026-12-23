import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { PresenceKind } from '@/lib/presence'
import { FomoIcon, PresenceIcon, XIcon } from './brand'

describe('brand icons', () => {
  it('ignores unknown and Object.prototype presence kinds instead of crashing', () => {
    for (const bad of ['unknown', 'toString', 'constructor', '__proto__']) {
      expect(renderToStaticMarkup(<PresenceIcon kind={bad as PresenceKind} />)).toBe('')
    }
    expect(renderToStaticMarkup(<PresenceIcon kind="x" />)).toContain('<svg')
  })

  it('keeps decorative icons aria-hidden, exposes labeled icons, and respects explicit overrides', () => {
    for (const Icon of [XIcon, FomoIcon]) {
      expect(renderToStaticMarkup(<Icon />)).toContain('aria-hidden="true"')

      const byLabel = renderToStaticMarkup(<Icon aria-label="Profile" />)
      expect(byLabel).toContain('aria-label="Profile"')
      expect(byLabel).not.toContain('aria-hidden="true"')

      const byLabelledBy = renderToStaticMarkup(<Icon aria-labelledby="heading-1" />)
      expect(byLabelledBy).toContain('aria-labelledby="heading-1"')
      expect(byLabelledBy).not.toContain('aria-hidden="true"')

      expect(renderToStaticMarkup(<Icon aria-label="Profile" aria-hidden={true} />)).toContain('aria-hidden="true"')
      expect(renderToStaticMarkup(<Icon aria-hidden={false} />)).toContain('aria-hidden="false"')
    }
  })
})

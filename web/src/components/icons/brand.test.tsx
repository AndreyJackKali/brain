import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { PresenceKind } from '@/lib/presence'
import { PresenceIcon, XIcon } from './brand'

describe('brand icons', () => {
  it('ignores unknown and Object.prototype presence kinds instead of crashing', () => {
    for (const bad of ['unknown', 'toString', 'constructor', '__proto__']) {
      expect(renderToStaticMarkup(<PresenceIcon kind={bad as PresenceKind} />)).toBe('')
    }
    expect(renderToStaticMarkup(<PresenceIcon kind="x" />)).toContain('<svg')
  })

  it('keeps decorative icons aria-hidden but exposes icons that carry an accessible label', () => {
    expect(renderToStaticMarkup(<XIcon />)).toContain('aria-hidden="true"')
    const labeled = renderToStaticMarkup(<XIcon aria-label="X" />)
    expect(labeled).toContain('aria-label="X"')
    expect(labeled).not.toContain('aria-hidden="true"')
  })
})

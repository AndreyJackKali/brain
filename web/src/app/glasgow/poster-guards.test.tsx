import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Poster } from './poster'

describe('Poster SVG fragment and accessibility guards', () => {
  it('emits strictly ASCII XML NCName and RFC 3986 fragment ids without raw useId punctuation', () => {
    const markup = renderToStaticMarkup(
      <>
        <Poster />
        <Poster />
      </>,
    )
    const ids = [...markup.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1])
    expect(ids).toHaveLength(8)
    expect(new Set(ids).size).toBe(8)
    for (const id of ids) {
      expect(id).toMatch(/^[A-Za-z_][A-Za-z0-9_-]*$/)
    }
    for (const m of markup.matchAll(/clip-path="url\(#([^)]+)\)"/g)) {
      expect(m[1]).toMatch(/^[A-Za-z_][A-Za-z0-9_-]*$/)
      expect(ids).toContain(m[1])
    }
  })

  it('marks the root svg non-focusable and hides decorative hoodie lettering from assistive tech', () => {
    const markup = renderToStaticMarkup(<Poster />)
    expect(markup).toMatch(/<svg\b[^>]*\bfocusable="false"/)
    expect(markup).toMatch(/<text\b[^>]*\baria-hidden="true"[^>]*>rector\?<\/text>/)
  })
})

import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ScrollArea, ScrollBar } from './scroll-area'

describe('ScrollArea', () => {
  it('preserves Base UI function className callbacks on ScrollArea and ScrollBar', () => {
    const html = renderToStaticMarkup(
      <ScrollArea className={(state) => `scroll-root-${state.scrolling ? 'moving' : 'idle'}`}>
        <div>content</div>
        <ScrollBar
          orientation="horizontal"
          keepMounted
          className={(state) => `scroll-bar-${state.orientation}`}
        />
      </ScrollArea>,
    )

    expect(html).toContain('scroll-root-idle')
    expect(html).toContain('scroll-bar-horizontal')
    expect(html).toContain('data-orientation="horizontal"')
  })

  it('merges string className alongside base classes on ScrollArea and ScrollBar', () => {
    const html = renderToStaticMarkup(
      <ScrollArea className="custom-root">
        <div>content</div>
        <ScrollBar keepMounted className="custom-bar" />
      </ScrollArea>,
    )

    expect(html).toContain('custom-root')
    expect(html).toContain('custom-bar')
    expect(html).toContain('relative')
  })
})

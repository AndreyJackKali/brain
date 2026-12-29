import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ScrollArea, ScrollBar } from './scroll-area'

describe('ScrollArea keyboard focus, orientation, and slot guards', () => {
  it('makes the scrollable viewport keyboard-focusable via tabIndex=0', () => {
    const html = renderToStaticMarkup(
      <ScrollArea>
        <p>Long content</p>
      </ScrollArea>,
    )

    const viewportTag = html.match(/<div\b[^>]*data-slot="scroll-area-viewport"[^>]*>/)?.[0]
    expect(viewportTag).toBeDefined()
    expect(viewportTag).toContain('tabindex="0"')
  })

  it('normalizes invalid runtime ScrollBar orientation to vertical and locks data-slot attributes', () => {
    const html = renderToStaticMarkup(
      <ScrollArea {...({ 'data-slot': 'bad-root' } as Record<string, string>)}>
        <div>body</div>
        <ScrollBar
          keepMounted
          orientation={'diagonal' as 'vertical'}
          className={(state) => `bar-orient-${String(state.orientation)}`}
          {...({ 'data-slot': 'bad-bar' } as Record<string, string>)}
        />
      </ScrollArea>,
    )

    expect(html).toContain('data-slot="scroll-area"')
    expect(html).toContain('data-slot="scroll-area-scrollbar"')
    expect(html).toContain('bar-orient-vertical')
    expect(html).toContain('data-orientation="vertical"')
    expect(html).not.toContain('bad-root')
    expect(html).not.toContain('bad-bar')
    expect(html).not.toContain('diagonal')
  })
})

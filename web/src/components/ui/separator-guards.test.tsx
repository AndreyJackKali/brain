import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Separator } from './separator'

describe('Separator decorative a11y, orientation, and slot guards', () => {
  it('renders decorative separators with role="none" and no prohibited aria-orientation attribute', () => {
    const html = renderToStaticMarkup(<Separator decorative orientation="vertical" />)

    expect(html).toContain('data-slot="separator"')
    expect(html).toContain('data-orientation="vertical"')
    expect(html).toContain('role="none"')
    expect(html).not.toContain('aria-orientation=')
    expect(html).not.toContain('decorative=')
  })

  it('normalizes invalid runtime orientation to horizontal and prevents spread props from overriding data-slot', () => {
    const html = renderToStaticMarkup(
      <Separator
        orientation={'diagonal' as 'horizontal'}
        className={(state) => `sep-orient-${String(state.orientation)}`}
        {...({ 'data-slot': 'wrong-slot' } as Record<string, string>)}
      />,
    )

    expect(html).toContain('data-slot="separator"')
    expect(html).toContain('sep-orient-horizontal')
    expect(html).toContain('aria-orientation="horizontal"')
    expect(html).not.toContain('wrong-slot')
    expect(html).not.toContain('diagonal')
  })
})

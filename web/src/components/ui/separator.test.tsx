import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Separator } from './separator'

describe('Separator', () => {
  it('preserves Base UI function className callbacks with orientation state', () => {
    const html = renderToStaticMarkup(
      <Separator
        orientation="vertical"
        className={(state) => `sep-${state.orientation}`}
      />,
    )

    expect(html).toContain('sep-vertical')
    expect(html).toContain('aria-orientation="vertical"')
    expect(html).toContain('bg-border')
  })

  it('merges string className alongside base classes', () => {
    const html = renderToStaticMarkup(<Separator className="my-sep" />)

    expect(html).toContain('my-sep')
    expect(html).toContain('bg-border')
  })
})

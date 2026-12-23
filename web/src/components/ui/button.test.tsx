import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Button } from './button'

describe('Button', () => {
  it('keeps nativeButton=false when render is set even if nativeButton is explicitly passed as undefined', () => {
    const html = renderToStaticMarkup(
      <Button render={<a href="/docs" />} nativeButton={undefined}>
        Docs
      </Button>,
    )

    expect(html).toContain('<a ')
    expect(html).toContain('role="button"')
    expect(html).not.toContain('type="button"')
  })

  it('respects an explicit nativeButton={true} override when rendering a custom button element', () => {
    const html = renderToStaticMarkup(
      <Button render={<button type="submit" />} nativeButton={true}>
        Submit
      </Button>,
    )

    expect(html).toContain('<button')
    expect(html).not.toContain('role="button"')
  })

  it('preserves Base UI function className callbacks alongside variant classes', () => {
    const html = renderToStaticMarkup(
      <Button
        variant="outline"
        disabled
        className={(state) => (state.disabled ? 'btn-is-disabled' : 'btn-is-enabled')}
      >
        Off
      </Button>,
    )

    expect(html).toContain('btn-is-disabled')
    expect(html).toContain('border-neon-cyan/40')
  })
})

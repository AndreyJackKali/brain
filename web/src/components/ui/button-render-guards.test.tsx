import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Button } from './button'

describe('Button render and disabled link guards', () => {
  it('strips href from disabled anchor render targets so static HTML cannot navigate while keeping enabled anchors intact', () => {
    const disabledLink = renderToStaticMarkup(
      <Button render={<a href="/world" />} disabled>
        Enter world
      </Button>,
    )

    expect(disabledLink).toContain('<a ')
    expect(disabledLink).toContain('aria-disabled="true"')
    expect(disabledLink).not.toContain('href=')

    const enabledLink = renderToStaticMarkup(
      <Button render={<a href="/world" />}>Enter world</Button>,
    )
    expect(enabledLink).toContain('href="/world"')
  })

  it('infers nativeButton=true for custom <button> render elements and keeps data-slot="button" authoritative', () => {
    const submitBtn = renderToStaticMarkup(
      <Button
        render={<button type="submit" />}
        {...({ 'data-slot': 'overridden-slot' } as Record<string, string>)}
      >
        Send
      </Button>,
    )

    expect(submitBtn).toContain('<button')
    expect(submitBtn).toContain('type="submit"')
    expect(submitBtn).not.toContain('role="button"')
    expect(submitBtn).toContain('data-slot="button"')
    expect(submitBtn).not.toContain('overridden-slot')
  })
})

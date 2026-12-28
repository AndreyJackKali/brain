import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Button } from './button'

describe('Button aria-disabled, unsafe href, and runtime variant guards', () => {
  it('strips href and locks tabIndex=-1 when aria-disabled is set on anchor render targets', () => {
    const viaButtonProp = renderToStaticMarkup(
      <Button render={<a href="/glasgow/" />} aria-disabled="true">
        Campaign
      </Button>,
    )
    expect(viaButtonProp).toContain('<a ')
    expect(viaButtonProp).not.toContain('href=')
    expect(viaButtonProp).toContain('tabindex="-1"')
    expect(viaButtonProp).toContain('aria-disabled="true"')

    const viaRenderProp = renderToStaticMarkup(
      <Button render={<a href="/glasgow/" aria-disabled={true} />}>
        Campaign
      </Button>,
    )
    expect(viaRenderProp).not.toContain('href=')
    expect(viaRenderProp).toContain('tabindex="-1"')
  })

  it('strips unsafe javascript, data, protocol-relative, credentialed, or control-tainted hrefs on enabled anchor buttons', () => {
    for (const unsafeHref of [
      'javascript:alert(1)',
      '  JAVASCRIPT:void(0) ',
      'data:text/html,<script>alert(1)</script>',
      'vbscript:msgbox(1)',
      '//evil.example/phish',
      'https://user:secret@example.com/path',
      'https://example.com/\u202Eevil',
      'https://evil.example\\@tinyterminal.wiki/',
    ]) {
      const html = renderToStaticMarkup(
        <Button render={<a href={unsafeHref} />}>Open</Button>,
      )
      expect(html).not.toContain('href=')
    }

    for (const safeHref of ['/glasgow/', '#ballot', 'https://github.com/tiny-terminal/brain', 'mailto:hi@tinyterminal.wiki']) {
      const html = renderToStaticMarkup(
        <Button render={<a href={safeHref} />}>Open</Button>,
      )
      expect(html).toContain(`href="${safeHref}"`)
    }
  })

  it('defaults untyped custom <button> render elements to type="button" and falls back on unknown runtime variant/size', () => {
    const customButton = renderToStaticMarkup(
      <Button render={<button className="custom-trigger" />}>Trigger</Button>,
    )
    expect(customButton).toContain('type="button"')

    const fallbackStyled = renderToStaticMarkup(
      <Button
        variant={'unknown-variant' as unknown as 'default'}
        size={'unknown-size' as unknown as 'default'}
      >
        Fallback
      </Button>,
    )
    expect(fallbackStyled).toContain('bg-primary')
    expect(fallbackStyled).toContain('h-8')
  })
})

import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Separator } from './separator'

describe('Separator custom render decorative stripping and orientation normalization', () => {
  it('strips prohibited aria-orientation and naming attributes on decorative custom element and function renders', () => {
    const customElemHtml = renderToStaticMarkup(
      <Separator
        decorative
        orientation="vertical"
        aria-label="leaked-outer-label"
        aria-labelledby="leaked-heading"
        render={<span className="custom-span" aria-label="leaked-inner-label" />}
      />,
    )

    expect(customElemHtml).toContain('<span')
    expect(customElemHtml).toContain('role="none"')
    expect(customElemHtml).toContain('custom-span')
    expect(customElemHtml).toContain('bg-border')
    expect(customElemHtml).not.toContain('aria-orientation=')
    expect(customElemHtml).not.toContain('aria-label=')
    expect(customElemHtml).not.toContain('aria-labelledby=')

    const customFnHtml = renderToStaticMarkup(
      <Separator
        decorative
        orientation="vertical"
        aria-label="leaked-fn-label"
        render={(renderProps) => <div data-custom="fn" {...renderProps} />}
      />,
    )

    expect(customFnHtml).toContain('data-custom="fn"')
    expect(customFnHtml).toContain('role="none"')
    expect(customFnHtml).not.toContain('aria-orientation=')
    expect(customFnHtml).not.toContain('aria-label=')
  })

  it('normalizes trimmed and uppercase vertical orientation strings', () => {
    const html = renderToStaticMarkup(
      <Separator orientation={'  VERTICAL  ' as 'vertical'} />,
    )

    expect(html).toContain('data-orientation="vertical"')
    expect(html).toContain('aria-orientation="vertical"')
  })
})

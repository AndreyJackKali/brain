import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Skeleton } from './skeleton'

describe('Skeleton className callbacks, reduced motion, a11y, and slot guards', () => {
  it('supports Base UI function className callbacks, adds motion-reduce guard, and hides purely decorative placeholders', () => {
    const html = renderToStaticMarkup(
      <Skeleton
        className={(state) => `skel-slot-${state.slot} h-4 w-24`}
        {...({ 'data-slot': 'clobbered-slot' } as Record<string, string>)}
      />,
    )

    expect(html).toContain('data-slot="skeleton"')
    expect(html).not.toContain('clobbered-slot')
    expect(html).toContain('skel-slot-skeleton')
    expect(html).toContain('h-4')
    expect(html).toContain('w-24')
    expect(html).toContain('motion-reduce:animate-none')
    expect(html).toContain('aria-hidden="true"')
  })

  it('keeps accessible semantic status skeletons visible to assistive technologies', () => {
    const html = renderToStaticMarkup(
      <Skeleton role="status" aria-label="Loading balance" className="h-6 w-32" />,
    )

    expect(html).toContain('role="status"')
    expect(html).toContain('aria-label="Loading balance"')
    expect(html).not.toContain('aria-hidden=')
  })
})

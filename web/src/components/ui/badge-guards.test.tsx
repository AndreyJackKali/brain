import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Badge } from './badge'

describe('Badge', () => {
  it('preserves Base UI function className callbacks alongside variant classes', () => {
    const html = renderToStaticMarkup(
      <Badge
        variant="outline"
        className={(state) => `badge-slot-${String(state.slot)}-${String(state.variant)}`}
      >
        Live
      </Badge>,
    )

    expect(html).toContain('badge-slot-badge-outline')
    expect(html).toContain('border-neon-cyan/40')
    expect(html).toContain('data-slot="badge"')
    expect(html).toContain('data-variant="outline"')
  })

  it('normalizes unknown runtime variants to default and prevents spread props from clobbering data-slot', () => {
    const html = renderToStaticMarkup(
      <Badge
        variant={'bogus' as 'default'}
        className="px-4"
        {...({ 'data-slot': 'wrong-slot', 'data-variant': 'wrong-variant' } as Record<string, string>)}
      >
        Safe
      </Badge>,
    )

    expect(html).toContain('bg-primary')
    expect(html).toContain('px-4')
    expect(html).not.toContain('px-2')
    expect(html).toContain('data-slot="badge"')
    expect(html).toContain('data-variant="default"')
    expect(html).not.toContain('wrong-slot')
  })
})

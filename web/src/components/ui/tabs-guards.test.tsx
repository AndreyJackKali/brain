import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Tabs, TabsContent, TabsList, TabsTrigger } from './tabs'

describe('Tabs orientation, variant, and slot guards', () => {
  it('normalizes invalid runtime orientation and variant values to horizontal and default', () => {
    const html = renderToStaticMarkup(
      <Tabs
        orientation={'diagonal' as 'horizontal'}
        defaultValue="one"
        className={(state) => `tabs-orient-${String(state.orientation)}`}
      >
        <TabsList variant={'bogus' as 'default'}>
          <TabsTrigger value="one">One</TabsTrigger>
        </TabsList>
        <TabsContent value="one">Panel</TabsContent>
      </Tabs>,
    )

    expect(html).toContain('tabs-orient-horizontal')
    expect(html).toContain('data-variant="default"')
    expect(html).toContain('bg-muted')
    expect(html).not.toContain('diagonal')
    expect(html).not.toContain('bogus')
  })

  it('prevents spread props from clobbering data-slot and data-variant across all Tabs primitives', () => {
    const html = renderToStaticMarkup(
      <Tabs
        defaultValue="one"
        {...({ 'data-slot': 'wrong-root' } as Record<string, string>)}
      >
        <TabsList
          variant="line"
          {...({ 'data-slot': 'wrong-list', 'data-variant': 'wrong-variant' } as Record<string, string>)}
        >
          <TabsTrigger
            value="one"
            {...({ 'data-slot': 'wrong-trigger' } as Record<string, string>)}
          >
            One
          </TabsTrigger>
        </TabsList>
        <TabsContent
          value="one"
          {...({ 'data-slot': 'wrong-content' } as Record<string, string>)}
        >
          Panel
        </TabsContent>
      </Tabs>,
    )

    expect(html).toContain('data-slot="tabs"')
    expect(html).toContain('data-slot="tabs-list"')
    expect(html).toContain('data-variant="line"')
    expect(html).toContain('data-slot="tabs-trigger"')
    expect(html).toContain('data-slot="tabs-content"')
    expect(html).not.toContain('wrong-')
  })
})

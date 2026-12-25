import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Tabs, TabsContent, TabsList, TabsTrigger } from './tabs'

describe('Tabs', () => {
  it('forwards vertical orientation to TabsPrimitive.Root so tablist and tabs expose vertical orientation', () => {
    const html = renderToStaticMarkup(
      <Tabs orientation="vertical" defaultValue="one">
        <TabsList>
          <TabsTrigger value="one">One</TabsTrigger>
        </TabsList>
        <TabsContent value="one">Panel</TabsContent>
      </Tabs>,
    )

    expect(html).toContain('aria-orientation="vertical"')
    expect(html).toMatch(/role="tablist"[^>]*data-orientation="vertical"|data-orientation="vertical"[^>]*role="tablist"/)
    expect(html).toMatch(/role="tab"[^>]*data-orientation="vertical"|data-orientation="vertical"[^>]*role="tab"/)
    expect(html).not.toContain('data-orientation="horizontal"')
  })

  it('preserves Base UI function className callbacks on Tabs, TabsList, TabsTrigger, and TabsContent', () => {
    const html = renderToStaticMarkup(
      <Tabs
        orientation="vertical"
        defaultValue="one"
        className={(state) => `root-${state.orientation}`}
      >
        <TabsList className={(state) => `list-${state.orientation}`}>
          <TabsTrigger value="one" className={(state) => `tab-${state.active ? 'active' : 'idle'}`}>
            One
          </TabsTrigger>
        </TabsList>
        <TabsContent value="one" className={(state) => `panel-${state.hidden ? 'hidden' : 'shown'}`}>
          Panel
        </TabsContent>
      </Tabs>,
    )

    expect(html).toContain('root-vertical')
    expect(html).toContain('list-vertical')
    expect(html).toContain('tab-active')
    expect(html).toContain('panel-shown')
  })
})

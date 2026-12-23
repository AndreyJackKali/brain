import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from './accordion'

describe('Accordion', () => {
  it('declares the use client directive for Next.js App Router compatibility', () => {
    const src = readFileSync(join(__dirname, 'accordion.tsx'), 'utf8')
    expect(src.trimStart().startsWith('"use client"') || src.trimStart().startsWith("'use client'")).toBe(true)
  })

  it('preserves Base UI function className callbacks across Accordion, Item, Trigger, and Content', () => {
    const html = renderToStaticMarkup(
      <Accordion
        defaultValue={['item-1']}
        className={(state) => `acc-root-${state.orientation}`}
      >
        <AccordionItem
          value="item-1"
          className={(state) => `acc-item-${state.open ? 'open' : 'closed'}`}
        >
          <AccordionTrigger className={(state) => `acc-trig-${state.open ? 'open' : 'closed'}`}>
            Heading
          </AccordionTrigger>
          <AccordionContent className={(state) => `acc-panel-${state.open ? 'open' : 'closed'}`}>
            Body
          </AccordionContent>
        </AccordionItem>
      </Accordion>,
    )

    expect(html).toContain('acc-root-vertical')
    expect(html).toContain('acc-item-open')
    expect(html).toContain('acc-trig-open')
    expect(html).toContain('acc-panel-open')
  })

  it('still merges string className on AccordionContent inner container', () => {
    const html = renderToStaticMarkup(
      <Accordion defaultValue={['item-1']}>
        <AccordionItem value="item-1">
          <AccordionTrigger>Heading</AccordionTrigger>
          <AccordionContent className="custom-body-class">Body</AccordionContent>
        </AccordionItem>
      </Accordion>,
    )

    expect(html).toContain('custom-body-class')
  })
})

import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from './accordion'

function classOfSlot(html: string, slot: string): string {
  const match = html.match(new RegExp(`data-slot="${slot}"[^>]*class="([^"]*)"`))
  expect(match, `expected element with data-slot="${slot}"`).not.toBeNull()
  return match![1]
}

describe('Accordion', () => {
  it('declares the use client directive for Next.js App Router compatibility', () => {
    const src = readFileSync(join(__dirname, 'accordion.tsx'), 'utf8')
    expect(src.trimStart().startsWith('"use client"') || src.trimStart().startsWith("'use client'")).toBe(true)
  })

  it('preserves Base UI function className callbacks alongside default classes on each intended element', () => {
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

    const rootClass = classOfSlot(html, 'accordion')
    expect(rootClass).toContain('flex w-full flex-col')
    expect(rootClass).toContain('acc-root-vertical')

    const itemClass = classOfSlot(html, 'accordion-item')
    expect(itemClass).toContain('not-last:border-b')
    expect(itemClass).toContain('acc-item-open')

    const triggerClass = classOfSlot(html, 'accordion-trigger')
    expect(triggerClass).toContain('group/accordion-trigger')
    expect(triggerClass).toContain('acc-trig-open')

    const panelClass = classOfSlot(html, 'accordion-content')
    expect(panelClass).toContain('overflow-hidden text-sm')
    expect(panelClass).toContain('acc-panel-open')

    const innerMatch = html.match(/data-slot="accordion-content"[^>]*><div class="([^"]*)">Body<\/div>/)
    expect(innerMatch).not.toBeNull()
    expect(innerMatch![1]).toContain('h-(--accordion-panel-height)')
    expect(innerMatch![1]).not.toContain('acc-panel-open')
  })

  it('merges string className onto the AccordionContent inner container while keeping panel defaults on the outer panel', () => {
    const html = renderToStaticMarkup(
      <Accordion defaultValue={['item-1']}>
        <AccordionItem value="item-1">
          <AccordionTrigger>Heading</AccordionTrigger>
          <AccordionContent className="custom-body-class">Body</AccordionContent>
        </AccordionItem>
      </Accordion>,
    )

    const panelClass = classOfSlot(html, 'accordion-content')
    expect(panelClass).toContain('overflow-hidden text-sm')
    expect(panelClass).not.toContain('custom-body-class')

    const innerMatch = html.match(/data-slot="accordion-content"[^>]*><div class="([^"]*)">Body<\/div>/)
    expect(innerMatch).not.toBeNull()
    expect(innerMatch![1]).toContain('h-(--accordion-panel-height)')
    expect(innerMatch![1]).toContain('custom-body-class')
  })
})

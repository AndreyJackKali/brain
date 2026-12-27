import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from './accordion'

describe('Accordion orientation, icon a11y, and data-slot guards', () => {
  it('locks authoritative data-slot attributes against spread overrides and normalizes invalid runtime orientation', () => {
    const html = renderToStaticMarkup(
      <Accordion
        defaultValue={['item-1']}
        orientation={'diagonal' as 'vertical'}
        className={(state) => `orient-${String(state.orientation)}`}
        {...({ 'data-slot': 'clobbered-root' } as Record<string, string>)}
      >
        <AccordionItem
          value="item-1"
          {...({ 'data-slot': 'clobbered-item' } as Record<string, string>)}
        >
          <AccordionTrigger {...({ 'data-slot': 'clobbered-trigger' } as Record<string, string>)}>
            Question
          </AccordionTrigger>
          <AccordionContent {...({ 'data-slot': 'clobbered-content' } as Record<string, string>)}>
            Answer
          </AccordionContent>
        </AccordionItem>
      </Accordion>,
    )

    expect(html).toContain('orient-vertical')
    expect(html).toContain('data-slot="accordion"')
    expect(html).toContain('data-slot="accordion-item"')
    expect(html).toContain('data-slot="accordion-header"')
    expect(html).toContain('data-slot="accordion-trigger"')
    expect(html).toContain('data-slot="accordion-content"')
    expect(html).not.toContain('clobbered-')
    expect(html).not.toContain('diagonal')
  })

  it('marks both decorative trigger chevron icons aria-hidden and non-focusable', () => {
    const html = renderToStaticMarkup(
      <Accordion defaultValue={['item-1']}>
        <AccordionItem value="item-1">
          <AccordionTrigger>Question</AccordionTrigger>
          <AccordionContent>Answer</AccordionContent>
        </AccordionItem>
      </Accordion>,
    )

    const icons = [...html.matchAll(/<svg\b[^>]*data-slot="accordion-trigger-icon"[^>]*>/g)].map(
      (m) => m[0],
    )
    expect(icons).toHaveLength(2)
    for (const svgTag of icons) {
      expect(svgTag).toContain('aria-hidden="true"')
      expect(svgTag).toContain('focusable="false"')
    }
  })
})

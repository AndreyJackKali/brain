import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from './accordion'

describe('Accordion disabled trigger styles, value list sanitization, and button type guards', () => {
  it('applies native disabled and data-disabled classes and prevents invalid button types from defaulting to form submit', () => {
    const html = renderToStaticMarkup(
      <Accordion
        defaultValue={['item-1', null as unknown as string, 'item-1']}
        orientation={' HORIZONTAL ' as 'horizontal'}
        className={(state) => `orient-${state.orientation}`}
      >
        <AccordionItem value="item-1" disabled>
          <AccordionTrigger {...({ type: '   ' } as Record<string, string>)}>
            Locked Question
          </AccordionTrigger>
          <AccordionContent>Locked Answer</AccordionContent>
        </AccordionItem>
      </Accordion>,
    )

    expect(html).toContain('orient-horizontal')
    expect(html).toContain('disabled:pointer-events-none')
    expect(html).toContain('disabled:opacity-50')
    expect(html).toContain('data-disabled:pointer-events-none')
    expect(html).toContain('data-disabled:opacity-50')
    expect(html).toContain('type="button"')
    expect(html).not.toContain('type="   "')
  })

  it('guards non-array runtime defaultValue inputs without crashing server rendering', () => {
    const html = renderToStaticMarkup(
      <Accordion defaultValue={'not-an-array' as unknown as string[]}>
        <AccordionItem value="item-1">
          <AccordionTrigger>Question</AccordionTrigger>
          <AccordionContent>Answer</AccordionContent>
        </AccordionItem>
      </Accordion>,
    )

    expect(html).toContain('data-slot="accordion"')
    expect(html).toContain('aria-expanded="false"')
  })
})

import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import {
  Accordion,
  Badge,
  Button,
  ScrollArea,
  Separator,
  Skeleton,
  Tabs,
  Tooltip,
  TooltipProvider,
  UI_DATA_SLOTS,
  badgeVariants,
  buttonVariants,
  normalizeUiDataSlot,
  tabsListVariants,
} from './index'

describe('UI primitives barrel and canonical data-slot registry', () => {
  it('re-exports every UI primitive and variant helper cleanly', () => {
    expect(typeof Accordion).toBe('function')
    expect(typeof Badge).toBe('function')
    expect(typeof Button).toBe('function')
    expect(typeof ScrollArea).toBe('function')
    expect(typeof Separator).toBe('function')
    expect(typeof Skeleton).toBe('function')
    expect(typeof Tabs).toBe('function')
    expect(typeof Tooltip).toBe('function')
    expect(typeof TooltipProvider).toBe('function')
    expect(typeof badgeVariants).toBe('function')
    expect(typeof buttonVariants).toBe('function')
    expect(typeof tabsListVariants).toBe('function')

    const html = renderToStaticMarkup(
      <div>
        <Button>Act</Button>
        <Badge>Live</Badge>
        <Separator decorative />
        <Skeleton />
      </div>,
    )
    expect(html).toContain('data-slot="button"')
    expect(html).toContain('data-slot="badge"')
    expect(html).toContain('data-slot="separator"')
    expect(html).toContain('data-slot="skeleton"')
  })

  it('freezes UI_DATA_SLOTS and rejects prototype keys, controls, and invisible format characters in normalizeUiDataSlot', () => {
    expect(Object.isFrozen(UI_DATA_SLOTS)).toBe(true)
    expect(normalizeUiDataSlot('  TOOLTIP-ARROW ')).toBe('tooltip-arrow')
    expect(normalizeUiDataSlot('button')).toBe('button')
    expect(normalizeUiDataSlot('__proto__')).toBeNull()
    expect(normalizeUiDataSlot('constructor')).toBeNull()
    expect(normalizeUiDataSlot('toString')).toBeNull()
    expect(normalizeUiDataSlot('button\u200b')).toBeNull()
    expect(normalizeUiDataSlot('button\u0000')).toBeNull()
    expect(normalizeUiDataSlot('unknown-slot')).toBeNull()
    expect(normalizeUiDataSlot(42)).toBeNull()
  })
})

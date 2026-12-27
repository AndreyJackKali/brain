import type { ReactElement } from 'react'
import { Tooltip as TooltipPrimitive } from '@base-ui/react/tooltip'
import { describe, expect, it } from 'vitest'
import { TooltipContent, TooltipProvider, TooltipTrigger } from './tooltip'

describe('Tooltip offset, timer, and slot guards', () => {
  it('clamps negative or non-finite TooltipProvider delays and preserves data-slot attributes', () => {
    const nanProvider = TooltipProvider({
      delay: Number.NaN,
      closeDelay: -250,
      children: null,
      ...({ 'data-slot': 'leaked-slot' } as Record<string, string>),
    }) as ReactElement<TooltipPrimitive.Provider.Props & { 'data-slot'?: string }>

    expect(nanProvider.props.delay).toBe(0)
    expect(nanProvider.props.closeDelay).toBe(0)
    expect(nanProvider.props['data-slot']).toBe('tooltip-provider')

    const trigger = TooltipTrigger({
      children: 'hover',
      ...({ 'data-slot': 'wrong-trigger' } as Record<string, string>),
    }) as ReactElement<{ 'data-slot'?: string }>
    expect(trigger.props['data-slot']).toBe('tooltip-trigger')
  })

  it('replaces non-finite sideOffset and alignOffset with safe defaults and hides the decorative arrow from assistive tech', () => {
    const portal = TooltipContent({
      sideOffset: Number.NaN,
      alignOffset: Number.POSITIVE_INFINITY,
      children: 'tip',
      ...({ 'data-slot': 'wrong-content' } as Record<string, string>),
    }) as ReactElement<{
      children: ReactElement<
        TooltipPrimitive.Positioner.Props & {
          children: ReactElement<
            TooltipPrimitive.Popup.Props & {
              'data-slot'?: string
              children: [unknown, ReactElement<{ 'aria-hidden'?: string; 'data-slot'?: string }>]
            }
          >
        }
      >
    }>

    const positioner = portal.props.children
    expect(positioner.props.sideOffset).toBe(4)
    expect(positioner.props.alignOffset).toBe(0)

    const popup = positioner.props.children
    expect(popup.props['data-slot']).toBe('tooltip-content')

    const arrow = popup.props.children[1]
    expect(arrow.props['aria-hidden']).toBe('true')
    expect(arrow.props['data-slot']).toBe('tooltip-arrow')
  })
})

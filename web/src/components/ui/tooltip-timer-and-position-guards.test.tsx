import type { ReactElement } from 'react'
import { Tooltip as TooltipPrimitive } from '@base-ui/react/tooltip'
import { describe, expect, it } from 'vitest'
import { Tooltip, TooltipContent, TooltipProvider } from './tooltip'

describe('Tooltip 32-bit timer cap, callback offset sanitization, and side/align guards', () => {
  it('caps overflowing TooltipProvider timer delays at 2147483647 ms and normalizes -0 to 0', () => {
    const provider = TooltipProvider({
      delay: 5_000_000_000,
      closeDelay: -0,
      children: null,
    }) as ReactElement<TooltipPrimitive.Provider.Props>

    expect(provider.props.delay).toBe(2_147_483_647)
    expect(Object.is(provider.props.closeDelay, 0)).toBe(true)

    const root = Tooltip({
      children: null,
      ...({ 'data-slot': 'overridden-tooltip' } as Record<string, string>),
    }) as ReactElement<{ 'data-slot'?: string }>
    expect(root.props['data-slot']).toBe('tooltip')
  })

  it('guards non-finite offset callback return values, normalizes side/align strings, and marks arrow non-focusable', () => {
    const portal = TooltipContent({
      side: ' BOTTOM ' as 'bottom',
      align: 'invalid-align' as 'center',
      sideOffset: (() => Number.NaN) as unknown as TooltipPrimitive.Positioner.Props['sideOffset'],
      alignOffset: (() => -0) as unknown as TooltipPrimitive.Positioner.Props['alignOffset'],
      children: 'tip',
    }) as ReactElement<{
      children: ReactElement<
        TooltipPrimitive.Positioner.Props & {
          children: ReactElement<{
            children: [unknown, ReactElement<{ tabIndex?: number }>]
          }>
        }
      >
    }>

    const positioner = portal.props.children
    expect(positioner.props.side).toBe('bottom')
    expect(positioner.props.align).toBe('center')
    expect(typeof positioner.props.sideOffset).toBe('function')
    expect((positioner.props.sideOffset as (...args: unknown[]) => number)({})).toBe(4)
    const resolvedAlignOffset = (positioner.props.alignOffset as (...args: unknown[]) => number)({})
    expect(Object.is(resolvedAlignOffset, 0)).toBe(true)

    const arrow = positioner.props.children.props.children[1]
    expect(arrow.props.tabIndex).toBe(-1)

    const fallbackSidePortal = TooltipContent({
      side: 'diagonal' as 'top',
      align: ' END ' as 'end',
      sideOffset: -0,
      alignOffset: (() => 14) as unknown as TooltipPrimitive.Positioner.Props['alignOffset'],
      children: 'tip',
    }) as typeof portal
    expect(fallbackSidePortal.props.children.props.side).toBe('top')
    expect(fallbackSidePortal.props.children.props.align).toBe('end')
    expect(Object.is(fallbackSidePortal.props.children.props.sideOffset, 0)).toBe(true)
    expect((fallbackSidePortal.props.children.props.alignOffset as (...args: unknown[]) => number)({})).toBe(14)
  })
})

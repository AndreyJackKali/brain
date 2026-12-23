import type { ReactElement } from 'react'
import { Tooltip as TooltipPrimitive } from '@base-ui/react/tooltip'
import { describe, expect, it } from 'vitest'
import { TooltipContent } from './tooltip'

function getPopupElement(
  props: Parameters<typeof TooltipContent>[0],
): ReactElement<TooltipPrimitive.Popup.Props> {
  const portal = TooltipContent(props) as ReactElement<{
    children: ReactElement<{
      children: ReactElement<TooltipPrimitive.Popup.Props>
    }>
  }>
  return portal.props.children.props.children
}

describe('TooltipContent', () => {
  it('preserves Base UI function className callbacks with popup state', () => {
    const popup = getPopupElement({
      children: 'hello',
      className: (state) => `tip-${state.side}-${state.align}-${state.open ? 'open' : 'closed'}`,
    })

    expect(typeof popup.props.className).toBe('function')
    const resolver = popup.props.className as (
      state: TooltipPrimitive.Popup.State,
    ) => string | undefined
    const resolved = resolver({
      open: true,
      side: 'bottom',
      align: 'end',
      instant: undefined,
      transitionStatus: undefined,
    })

    expect(resolved).toContain('tip-bottom-end-open')
    expect(resolved).toContain('inline-flex')
  })

  it('merges string className alongside base classes with Tailwind precedence', () => {
    const popup = getPopupElement({
      children: 'hello',
      className: 'my-tip px-6',
    })

    expect(typeof popup.props.className).toBe('string')
    expect(popup.props.className).toContain('my-tip')
    expect(popup.props.className).toContain('px-6')
    expect(popup.props.className).not.toContain('px-3')
  })
})

import { describe, expect, it } from 'vitest'
import { cn } from './utils'

describe('cn class utility guards', () => {
  it('recomputes classes when caller mutates dictionary or array arguments in place', () => {
    const flags: Record<string, boolean> = { hidden: true, block: false }
    expect(cn('flex', flags)).toBe('hidden')

    flags.hidden = false
    flags.block = true
    expect(cn('flex', flags)).toBe('block')

    const dynamicList = ['p-2']
    expect(cn('p-4', dynamicList)).toBe('p-2')

    dynamicList[0] = 'p-6'
    expect(cn('p-4', dynamicList)).toBe('p-6')
  })

  it('ignores inherited prototype properties, non-finite numbers, and cyclic arrays', () => {
    const proto = { 'bg-red-500': true }
    const dict = Object.create(proto) as Record<string, boolean>
    dict['text-sm'] = true
    expect(cn('text-lg', dict)).toBe('text-sm')

    expect(cn('px-2', Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, Number.NaN)).toBe('px-2')

    const cyclic: unknown[] = ['py-1', 'py-3']
    cyclic.push(cyclic)
    expect(cn(cyclic as Parameters<typeof cn>[0])).toBe('py-3')
  })
})

import { describe, expect, it } from 'vitest'
import { DUTIES, shiftAt, slotStart, type Slot } from './day'

describe('slotStart HH:MM validation and shiftAt screen array isolation', () => {
  it('rejects out-of-range, negative, or malformed HH:MM slot times instead of wrapping modulo 1440', () => {
    const base: Omit<Slot, 'at'> = { duty: 'gm', job: 'gm', tz: 'UTC', lasts: 20, what: 'test' }
    for (const badAt of ['25:70', '-30:00', '24:00', '12:60', '9:05', '12:00:00', '', 'noon']) {
      expect(Number.isNaN(slotStart({ ...base, at: badAt })), badAt).toBe(true)
    }
    expect(slotStart({ ...base, at: '00:00', tz: 'IST' })).toBe(1110)
    expect(slotStart({ ...base, at: '23:59', tz: 'UTC' })).toBe(1439)
  })

  it('clones shift.screen so caller mutations never corrupt global DUTIES definitions', () => {
    const baseline = [...DUTIES.x.screen]
    const first = shiftAt(0)
    expect(first.id).toBe('x')
    first.screen.push('> injected')
    first.screen[0] = 'corrupted'

    expect(DUTIES.x.screen).toEqual(baseline)
    expect(shiftAt(0).screen).toEqual(baseline)
  })
})

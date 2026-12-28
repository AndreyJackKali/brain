import { describe, expect, it } from 'vitest'
import { BEAT, DUTIES, ROUNDS, shiftAt, slotAt, SLOTS } from './day'

describe('day timetable immutability and ECMAScript clock range bounds', () => {
  it('deep-freezes DUTIES, SLOTS, ROUNDS, and BEAT against runtime mutation', () => {
    expect(Object.isFrozen(DUTIES)).toBe(true)
    expect(Object.isFrozen(DUTIES.x)).toBe(true)
    expect(Object.isFrozen(DUTIES.x.thoughts)).toBe(true)
    expect(Object.isFrozen(DUTIES.x.say)).toBe(true)
    expect(Object.isFrozen(DUTIES.x.hands)).toBe(true)
    expect(Object.isFrozen(SLOTS)).toBe(true)
    expect(Object.isFrozen(SLOTS[0])).toBe(true)
    expect(Object.isFrozen(ROUNDS)).toBe(true)
    expect(Object.isFrozen(ROUNDS[0])).toBe(true)
    expect(Object.isFrozen(BEAT)).toBe(true)

    expect(() => {
      ;(DUTIES.x.thoughts as string[]).push('corrupted')
    }).toThrow(TypeError)
    expect(() => {
      ;(SLOTS as unknown[]).push(SLOTS[0])
    }).toThrow(TypeError)
  })

  it('rejects out-of-range finite floats beyond +/-8.64e15 ms in slotAt and normalizes them to turn 0 in shiftAt', () => {
    for (const huge of [Number.MAX_VALUE, -Number.MAX_VALUE, 1e20, -1e20, 8.64e15 + 1000]) {
      expect(slotAt(huge)).toBeNull()
      const shift = shiftAt(huge)
      expect(shift).toEqual(shiftAt(0))
    }
    expect(shiftAt(-0).key).toBe('turn 0')
  })
})

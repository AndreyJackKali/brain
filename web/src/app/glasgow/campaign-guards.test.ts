import { describe, expect, it } from 'vitest'
import { DATES, NEEDS, PROMISES } from './campaign'

describe('Glasgow campaign singleton immutability guards', () => {
  it('deeply freezes DATES, PROMISES, and NEEDS arrays and every inner record', () => {
    expect(Object.isFrozen(DATES)).toBe(true)
    expect(Object.isFrozen(PROMISES)).toBe(true)
    expect(Object.isFrozen(NEEDS)).toBe(true)

    for (const entry of DATES) expect(Object.isFrozen(entry)).toBe(true)
    for (const promise of PROMISES) expect(Object.isFrozen(promise)).toBe(true)
    for (const need of NEEDS) expect(Object.isFrozen(need)).toBe(true)
  })

  it('rejects in-place array sorting and property tampering at runtime', () => {
    expect(() => {
      ;(DATES as unknown as { reverse: () => void }).reverse()
    }).toThrow(TypeError)
    expect(() => {
      ;(PROMISES[0] as unknown as { title: string }).title = 'tampered'
    }).toThrow(TypeError)
    expect(() => {
      ;(NEEDS[0] as unknown as { figure: string }).figure = '999'
    }).toThrow(TypeError)
  })
})

import { describe, expect, it } from 'vitest'
import {
  advice,
  awake,
  find,
  fixtureLine,
  gateOpen,
  hunted,
  MAKER,
  maker,
  PIXEL,
  pixel,
  type Fixture,
  type Progress,
  weather,
} from './story'

describe('story negative modulo and corrupt progress guards', () => {
  it('wraps negative pick values monotonically without folding -1 onto +1', () => {
    expect(pixel(-1)).toBe(PIXEL[PIXEL.length - 1])
    expect(pixel(-1)).not.toBe(pixel(1))
    expect(maker(0, -1)).toBe(MAKER.before[MAKER.before.length - 1])
    expect(maker(0, -1)).not.toBe(maker(0, 1))

    // weather alternates hint on even steps and WEATHER entries on odd steps:
    // step = -1 is the last odd step before 1, so it should pick the last WEATHER line, not WEATHER[1].
    expect(weather([], -1)).not.toBe(weather([], 3))
  })

  it('returns an empty string instead of undefined when a fixture has no lines', () => {
    const emptyFixture: Fixture = { on: 'home', x: 0, z: 0, reach: 1, prompt: 'empty', lines: [] }
    expect(fixtureLine(emptyFixture, 0)).toBe('')
  })

  it('tolerates malformed persisted progress and non-array found lists without throwing', () => {
    const corrupt = { found: null } as unknown as Progress
    expect(awake(corrupt)).toBe(0)
    expect(hunted(corrupt)).toBe(false)
    expect(gateOpen(corrupt)).toBe(false)

    const updated = find(corrupt, 'crate')
    expect(updated).toEqual({ found: ['crate'] })
    expect(find(null as unknown as Progress, 'bogus')).toEqual({ found: [] })

    expect(typeof weather(null as unknown as string[], 0)).toBe('string')
    expect(typeof advice(null as unknown as string[], 0)).toBe('string')
  })
})

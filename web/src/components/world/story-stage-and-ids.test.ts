import { describe, expect, it } from 'vitest'
import { CHATTER, chatter, find, fixtureLine, MAKER, maker, THOUGHTS, thought, type Fixture } from './story'

describe('story infinite found stage and canonical progress ids', () => {
  it('treats Infinity, -Infinity, and NaN found counts as stage 0 rather than unlocked stage 2 or maker.after', () => {
    for (const badFound of [Infinity, -Infinity, NaN, -3]) {
      expect(CHATTER[0]).toContain(chatter(badFound, 0))
      expect(MAKER.before).toContain(maker(badFound, 0))
      expect(THOUGHTS[0]).toContain(thought(null, badFound, 1))
    }
  })

  it('strips unknown and duplicate tear ids in find while preserving identity for already-canonical progress', () => {
    const clean = { found: ['blueprint', 'files'] }
    expect(find(clean, 'blueprint')).toBe(clean)
    expect(find(clean, 'unknown-tear')).toBe(clean)

    const polluted = { found: ['blueprint', 'bogus', 'blueprint', 42 as unknown as string] }
    expect(find(polluted, 'blueprint')).toEqual({ found: ['blueprint'] })
    expect(find(polluted, 'crate')).toEqual({ found: ['blueprint', 'crate'] })
  })

  it('filters non-string entries out of malformed fixture line arrays in fixtureLine', () => {
    const badFixture = { on: 'home', x: 0, z: 0, reach: 1, prompt: 'test', lines: [null, 123, 'hello'] } as unknown as Fixture
    expect(fixtureLine(badFixture, 0)).toBe('hello')
  })
})

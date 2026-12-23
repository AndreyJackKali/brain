import { describe, expect, it } from 'vitest'
import type { PlatformId } from './layout'
import { advice, awake, chatter, FIXTURES, fixtureLine, gateOpen, hunted, maker, pixel, TEARS, thought, weather } from './story'

describe('story selectors and progress guards', () => {
  it('returns real lines when pick is NaN or infinite', () => {
    for (const bad of [NaN, Infinity, -Infinity]) {
      expect(typeof chatter(0, bad)).toBe('string')
      expect(chatter(0, bad).length).toBeGreaterThan(0)
      expect(typeof thought('play', 0, bad)).toBe('string')
      expect(thought('play', 0, bad).length).toBeGreaterThan(0)
      expect(typeof maker(0, bad)).toBe('string')
      expect(maker(0, bad).length).toBeGreaterThan(0)
      expect(typeof weather([], bad)).toBe('string')
      expect(weather([], bad).length).toBeGreaterThan(0)
      expect(typeof pixel(bad)).toBe('string')
      expect(pixel(bad).length).toBeGreaterThan(0)
      expect(typeof fixtureLine(FIXTURES[0], bad)).toBe('string')
      expect(fixtureLine(FIXTURES[0], bad).length).toBeGreaterThan(0)
      expect(typeof advice([], bad)).toBe('string')
      expect(advice([], bad).length).toBeGreaterThan(0)
    }
  })

  it('ignores prototype keys in PLACE_THOUGHTS', () => {
    for (const key of ['toString', 'constructor', 'valueOf']) {
      const line = thought(key as PlatformId, 0, 0)
      expect(typeof line).toBe('string')
      expect(line.length).toBeGreaterThan(0)
    }
  })

  it('counts only unique valid tear ids in awake, hunted, and gateOpen', () => {
    const dupesAndBogus = { found: ['crate', 'crate', 'crate', 'bogus', 'nope', 'fake'] }
    expect(awake(dupesAndBogus)).toBe(1 / TEARS.length)
    expect(hunted(dupesAndBogus)).toBe(false)
    expect(gateOpen(dupesAndBogus)).toBe(false)

    const allPlusExtra = { found: [...TEARS.map((t) => t.id), 'crate', 'extra'] }
    expect(awake(allPlusExtra)).toBe(1)
    expect(hunted(allPlusExtra)).toBe(true)
    expect(gateOpen(allPlusExtra)).toBe(true)
  })
})

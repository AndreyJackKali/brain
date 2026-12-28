import { describe, expect, it } from 'vitest'
import { TEARS } from './story'
import {
  NEEDED,
  WARDENS_WAKE,
  findNearestHomeFixture,
  lookupTearById,
  selectCastThoughts,
  summarizeStoryProgress,
} from './story-selectors'

describe('world story-selectors', () => {
  it('summarizes tear progress, warden wake threshold, and gate unlock cleanly', () => {
    const initial = summarizeStoryProgress(null)
    expect(initial.foundIds).toEqual([])
    expect(initial.remainingIds).toHaveLength(NEEDED)
    expect(initial.nextTearPlatform).toBe('template')
    expect(initial.wardensAlerted).toBe(false)
    expect(initial.frontGateOpen).toBe(false)

    const mid = summarizeStoryProgress(['blueprint', 'FILES', 'blueprint', '__proto__', 42])
    expect(mid.foundIds).toEqual(['blueprint', 'files'])
    expect(mid.foundIds).toHaveLength(WARDENS_WAKE)
    expect(mid.wardensAlerted).toBe(true)
    expect(mid.frontGateOpen).toBe(false)
    expect(mid.nextTearPlatform).toBe('plan')

    const complete = summarizeStoryProgress(TEARS.map((t) => t.id))
    expect(complete.frontGateOpen).toBe(true)
    expect(complete.nextTearPlatform).toBeNull()
    expect(complete.awakeRatio).toBe(1)
  })

  it('guards prototype keys on tear and cast lookups and locates reachable home fixtures', () => {
    expect(lookupTearById('crate')?.on).toBe('act')
    expect(lookupTearById('__proto__')).toBeUndefined()
    expect(selectCastThoughts('patch')).toContain('i am helping')
    expect(selectCastThoughts('constructor')).toBeUndefined()

    expect(findNearestHomeFixture(-7.6, 4.1)?.prompt).toBe('poke the duck')
    expect(findNearestHomeFixture(100, 100)).toBeNull()
    expect(findNearestHomeFixture(Number.NaN, 0)).toBeNull()
  })
})

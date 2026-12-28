import { describe, expect, it } from 'vitest'
import { type PlatformId } from './layout'
import {
  PLATFORM_FIXTURES,
  WORLD_FIXTURES,
  describeFixtureSpot,
  fixturesOnPlatform,
  reachableFixtureAt,
} from './fixture-locator'

describe('fixture-locator selectors', () => {
  it('indexes house fixtures in a frozen null-prototype map with world coordinates', () => {
    expect(Object.getPrototypeOf(PLATFORM_FIXTURES)).toBeNull()
    expect(Object.isFrozen(PLATFORM_FIXTURES)).toBe(true)
    expect(WORLD_FIXTURES.length).toBeGreaterThanOrEqual(7)
    expect(fixturesOnPlatform('home').length).toBe(WORLD_FIXTURES.length)
    expect(fixturesOnPlatform('toString' as unknown as PlatformId)).toEqual([])
  })

  it('finds the closest reachable fixture within reach and resolves safe lines', () => {
    const bed = WORLD_FIXTURES[0]
    const hit = reachableFixtureAt(bed.worldX + 0.5, bed.worldZ, 0)
    expect(hit).not.toBeNull()
    expect(hit!.prompt).toBe(bed.prompt)
    expect(reachableFixtureAt(bed.worldX + 50, bed.worldZ)).toBeNull()
    expect(reachableFixtureAt(Number.NaN, 0)).toBeNull()

    const spot = describeFixtureSpot(0, 0)
    expect(spot).not.toBeNull()
    expect(spot!.line.length).toBeGreaterThan(0)
    expect(describeFixtureSpot(-1, 0)).toBeNull()
  })
})

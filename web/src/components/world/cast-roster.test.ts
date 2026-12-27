import { describe, expect, it } from 'vitest'
import {
  canPatPatchFrom,
  CAST_ROSTER,
  castThoughtAt,
  lookupCastMember,
  PATCH_HEEL_DISTANCE,
  PATCH_PAT_REACH,
} from './cast-roster'
import { byId } from './layout'
import { CAST_THOUGHTS } from './story'

describe('cast-roster', () => {
  it('provides a frozen null-prototype roster matching world standing positions', () => {
    expect(Object.getPrototypeOf(CAST_ROSTER)).toBeNull()
    expect(Object.isFrozen(CAST_ROSTER)).toBe(true)
    expect(lookupCastMember('__proto__')).toBeNull()
    expect(lookupCastMember('constructor')).toBeNull()

    expect(CAST_ROSTER.senamakel.x).toBeCloseTo(byId.studio.x + 1.2)
    expect(CAST_ROSTER.drizzle.x).toBeCloseTo(byId.omen.x + 0.4)
    expect(CAST_ROSTER.pixel.x).toBeCloseTo(byId.home.x + 3.6)
    expect(CAST_ROSTER.patch.solid).toBe(false)
    expect(CAST_ROSTER.senamakel.solid).toBe(true)
  })

  it('wraps negative and non-finite thought picks safely and rejects unknown ids', () => {
    expect(castThoughtAt('patch', 0)).toBe(CAST_THOUGHTS.patch[0])
    expect(castThoughtAt('patch', -1)).toBe(CAST_THOUGHTS.patch[CAST_THOUGHTS.patch.length - 1])
    expect(castThoughtAt('senamakel', Number.NaN)).toBe(CAST_THOUGHTS.senamakel[0])
    expect(castThoughtAt('__proto__', 0)).toBe('')
  })

  it('guarantees a dog at heel is always within patting reach', () => {
    expect(PATCH_HEEL_DISTANCE).toBeLessThanOrEqual(PATCH_PAT_REACH)
    const { x, z } = CAST_ROSTER.patch
    expect(canPatPatchFrom(x + PATCH_HEEL_DISTANCE, z)).toBe(true)
    expect(canPatPatchFrom(x + PATCH_PAT_REACH + 0.1, z)).toBe(false)
    expect(canPatPatchFrom(Number.NaN, z)).toBe(false)
  })
})

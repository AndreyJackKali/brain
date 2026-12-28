import { describe, expect, it } from 'vitest'
import { byId } from './layout'
import { type Hand } from './skills'
import {
  DUTIES_BY_PLATFORM,
  DUTY_STATION_CATALOG,
  dutiesUsingHand,
  goalKeeperPosition,
  sleepingDuties,
} from './crowd-census'

describe('crowd-census selectors', () => {
  it('builds frozen null-prototype duty station catalogs and identifies sleeping duties', () => {
    expect(Object.getPrototypeOf(DUTY_STATION_CATALOG)).toBeNull()
    expect(Object.getPrototypeOf(DUTIES_BY_PLATFORM)).toBeNull()
    expect(Object.isFrozen(DUTY_STATION_CATALOG)).toBe(true)
    expect(sleepingDuties()).toContain('dream')
    expect(DUTIES_BY_PLATFORM.shout).toContain('x')
  })

  it('finds duties invoking a given hand and computes bounded goalkeeper lateral offsets', () => {
    const xDuties = dutiesUsingHand('x')
    expect(xDuties.some((d) => d.dutyId === 'x')).toBe(true)
    expect(dutiesUsingHand('toString' as unknown as Hand)).toEqual([])

    const atZero = goalKeeperPosition(0)
    expect(atZero.worldZ).toBeCloseTo(byId.play.z, 4)
    expect(atZero.lateralOffset).toBeCloseTo(0, 4)

    const nonFinite = goalKeeperPosition(Number.NaN)
    expect(nonFinite.lateralOffset).toBe(0)
  })
})

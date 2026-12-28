import { describe, expect, it } from 'vitest'
import { byId } from './layout'
import { HELLO, POLITE } from './teeny'
import {
  computeFollowTargetSpeed,
  interpolateTeenyBedPose,
  lookupTeenyPace,
  selectShiftWalkPace,
  shouldDisplayWorkScreen,
  stepShortestYaw,
  TEENY_HURRY_SPEED,
  TEENY_PACE_BY_MODE,
  TEENY_SPRINT_SPEED,
  TEENY_STROLL_SPEED,
} from './teeny-kinematics'

describe('teeny-kinematics', () => {
  it('exposes a frozen null-prototype pace map safe against prototype lookups', () => {
    expect(Object.getPrototypeOf(TEENY_PACE_BY_MODE)).toBeNull()
    expect(Object.isFrozen(TEENY_PACE_BY_MODE)).toBe(true)
    expect(lookupTeenyPace('__proto__')).toBeNull()
    expect(lookupTeenyPace('stroll')).toBe(TEENY_STROLL_SPEED)
    expect(lookupTeenyPace('hurry')).toBe(TEENY_HURRY_SPEED)
    expect(lookupTeenyPace('sprint')).toBeCloseTo(TEENY_SPRINT_SPEED, 8)
  })

  it('steps yaw across the +-PI seam along the shortest arc and guards non-finite inputs', () => {
    const from = Math.PI - 0.1
    const to = -Math.PI + 0.1
    const stepped = stepShortestYaw(from, to, 0.5)
    expect(stepped).toBeCloseTo(from + 0.2, 8)
    expect(stepShortestYaw(1.2, Number.NaN, 0.5)).toBe(1.2)
    expect(stepShortestYaw(1.2, 2.0, 0)).toBe(1.2)
  })

  it('selects shift paces, follow speed regimes, polite screen visibility, and bed arc poses', () => {
    expect(selectShiftWalkPace(30)).toBe(TEENY_STROLL_SPEED)
    expect(selectShiftWalkPace(30.1)).toBe(TEENY_HURRY_SPEED)

    expect(computeFollowTargetSpeed(1.9)).toEqual({ mode: 'idle', speed: 0 })
    const trail = computeFollowTargetSpeed(3.0)
    expect(trail.mode).toBe('trail')
    expect(trail.speed).toBeCloseTo(2 + 1.1 * 3.2, 8)
    expect(computeFollowTargetSpeed(7.5)).toEqual({ mode: 'pathfind', speed: TEENY_SPRINT_SPEED })

    expect(shouldDisplayWorkScreen(true, true, POLITE + 0.2)).toBe(true)
    expect(shouldDisplayWorkScreen(true, true, POLITE - 0.1)).toBe(false)

    const pose = interpolateTeenyBedPose(0, 0, 2, 1)
    expect(pose).toEqual({
      x: byId.home.x - 7.6,
      y: 2 + 1.02,
      z: byId.home.z - 7.6,
      helloSpot: HELLO,
    })
  })
})

import { describe, expect, it } from 'vitest'
import { BALL_RADIUS, BALL_START, COUNTER, PITCH, SEAT } from './activities'
import {
  deliveriesRemainingForTodo,
  deliveryRewardSparks,
  describePitchGeometry,
  findNearestReachableSpot,
  lookupStaticFunSpot,
  STATIC_FUN_SPOT_BY_ID,
} from './fun-spot-catalog'

describe('fun-spot-catalog', () => {
  it('exposes a frozen null-prototype static spot map aligned with terrace platforms', () => {
    expect(Object.getPrototypeOf(STATIC_FUN_SPOT_BY_ID)).toBeNull()
    expect(Object.isFrozen(STATIC_FUN_SPOT_BY_ID)).toBe(true)
    expect(lookupStaticFunSpot('__proto__')).toBeNull()
    expect(lookupStaticFunSpot('constructor')).toBeNull()

    const swap = lookupStaticFunSpot('swap-counter')
    expect(swap).toMatchObject({ x: COUNTER[0], z: COUNTER[1], reach: 1.9, platform: 'swap' })
    expect(lookupStaticFunSpot('fire-seat')).toMatchObject({ x: SEAT[0], z: SEAT[1], platform: 'nap' })
    expect(lookupStaticFunSpot('ship-pickup')?.platform).toBe('ship')
  })

  it('selects the nearest reachable spot and rejects out-of-reach or non-finite coordinates', () => {
    const spots = Object.values(STATIC_FUN_SPOT_BY_ID)
    const hit = findNearestReachableSpot(COUNTER[0] + 0.5, COUNTER[1] - 0.5, spots)
    expect(hit?.spot.id).toBe('swap-counter')
    expect(hit?.distance).toBeCloseTo(Math.hypot(0.5, -0.5), 8)

    expect(findNearestReachableSpot(9999, 9999, spots)).toBeNull()
    expect(findNearestReachableSpot(Number.NaN, 0, spots)).toBeNull()
  })

  it('computes brisk SHIP delivery rewards, remaining todo boxes, and pitch geometry', () => {
    expect(deliveryRewardSparks(12.4)).toBe(8)
    expect(deliveryRewardSparks(24.99)).toBe(8)
    expect(deliveryRewardSparks(25)).toBe(5)
    expect(deliveryRewardSparks(-1)).toBe(0)
    expect(deliveriesRemainingForTodo(0)).toBe(3)
    expect(deliveriesRemainingForTodo(2)).toBe(1)
    expect(deliveriesRemainingForTodo(5)).toBe(0)

    const pitch = describePitchGeometry()
    expect(pitch.playableGoalSpan).toBeCloseTo(2 * (PITCH.half - BALL_RADIUS), 8)
    expect(pitch.kickoffToGoalLine).toBeCloseTo(PITCH.line - BALL_START[0], 8)
  })
})

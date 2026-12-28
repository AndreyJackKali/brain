import { describe, expect, it } from 'vitest'
import { BRIDGES, PATROLLED, PLATFORMS } from './layout'
import {
  findNearestSafeHaven,
  lookupPatrolStatus,
  PATROL_BY_PLATFORM,
  summarizeBridgeSlopes,
} from './patrol-metrics'

describe('patrol-metrics', () => {
  it('exposes a frozen null-prototype patrol classifier matching PATROLLED and LOOP sets', () => {
    expect(Object.getPrototypeOf(PATROL_BY_PLATFORM)).toBeNull()
    expect(Object.isFrozen(PATROL_BY_PLATFORM)).toBe(true)
    expect(lookupPatrolStatus('__proto__')).toBeNull()
    expect(lookupPatrolStatus('constructor')).toBeNull()

    expect(lookupPatrolStatus('core')?.patrolled).toBe(true)
    expect(lookupPatrolStatus('core')?.inInnerLoop).toBe(false)
    expect(lookupPatrolStatus('plan')?.inInnerLoop).toBe(true)
    expect(lookupPatrolStatus('home')?.patrolled).toBe(false)

    const patrolledCount = PLATFORMS.filter((p) => PATROL_BY_PLATFORM[p.id].patrolled).length
    expect(patrolledCount).toBe(PATROLLED.length)
  })

  it('summarizes bridge grades and locates the closest unpatrolled safe haven', () => {
    const slopes = summarizeBridgeSlopes()
    expect(slopes.totalBridges).toBe(BRIDGES.length)
    expect(slopes.flatBridges + slopes.slopedBridges).toBe(BRIDGES.length)
    expect(slopes.slopedBridges).toBeGreaterThan(0)
    expect(slopes.maxAbsGrade).toBeGreaterThan(0)
    expect(slopes.totalBridgeSpan).toBeGreaterThan(100)

    expect(findNearestSafeHaven('unknown')).toBeNull()
    expect(findNearestSafeHaven('jam')).toEqual({ target: 'jam', hops: 0, path: ['jam'] })

    const fromTemplate = findNearestSafeHaven('template')
    expect(fromTemplate?.hops).toBe(1)
    expect(fromTemplate?.target).toBe('grow')

    const fromGate = findNearestSafeHaven('gate')
    expect(fromGate).not.toBeNull()
    expect(fromGate!.hops).toBe(3)
    expect(PATROL_BY_PLATFORM[fromGate!.target].patrolled).toBe(false)
  })
})

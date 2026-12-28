import { describe, expect, it } from 'vitest'
import { BEDS, DROPS, GROW_SECONDS, HATS, JAM_LENGTHS, PADS, RINGS, RUN_PAR, SPARKS, TODO } from './activities'
import {
  computeRunCourseMetrics,
  DROP_BY_PLATFORM,
  HAT_BY_ID,
  lookupDropForPlatform,
  lookupHat,
  lookupTodo,
  summarizeActivityTotals,
  summarizePurseEconomy,
  TODO_BY_ID,
} from './activity-catalog'

describe('activity-catalog', () => {
  it('exposes frozen null-prototype catalogs immune to prototype keys', () => {
    expect(Object.getPrototypeOf(TODO_BY_ID)).toBeNull()
    expect(Object.getPrototypeOf(HAT_BY_ID)).toBeNull()
    expect(Object.getPrototypeOf(DROP_BY_PLATFORM)).toBeNull()
    expect(Object.isFrozen(TODO_BY_ID)).toBe(true)
    expect(Object.isFrozen(HAT_BY_ID)).toBe(true)
    expect(lookupTodo('__proto__')).toBeNull()
    expect(lookupHat('constructor')).toBeNull()
    expect(lookupDropForPlatform('toString')).toBeNull()
    expect(lookupTodo('jam')?.text).toBe('Play the whole tune back at JAM')
    expect(lookupHat('crown')?.cost).toBe(50)
    expect(lookupDropForPlatform('grow')?.to).toBe('grow')
  })

  it('computes purse wardrobe affordability and remaining spark deficit accurately', () => {
    const summary = summarizePurseEconomy({
      sparks: 20,
      owned: ['party'],
      wearing: 'party',
    })
    const totalCost = HATS.reduce((acc, h) => acc + h.cost, 0)
    expect(summary.totalWardrobeCost).toBe(totalCost)
    expect(summary.ownedCount).toBe(1)
    expect(summary.unownedCount).toBe(HATS.length - 1)
    expect(summary.affordableUnowned).toEqual(['hard', 'phones'])
    expect(summary.remainingSparksNeeded).toBe(totalCost - 8 - 20)
  })

  it('measures run-course polyline legs and global activity counts', () => {
    const metrics = computeRunCourseMetrics()
    expect(metrics.ringCount).toBe(RINGS.length)
    expect(metrics.legDistances).toHaveLength(RINGS.length)
    expect(metrics.parSeconds).toBe(RUN_PAR)
    expect(metrics.totalDistance).toBeGreaterThan(100)
    expect(metrics.requiredSpeed).toBeCloseTo(metrics.totalDistance / RUN_PAR, 8)

    const totals = summarizeActivityTotals()
    expect(totals).toEqual({
      todoCount: TODO.length,
      looseSparkCount: SPARKS.length,
      jamPadCount: PADS.length,
      jamTotalNotesPlayed: JAM_LENGTHS.reduce((a, b) => a + b, 0),
      gardenBedCount: BEDS.length,
      gardenGrowSeconds: GROW_SECONDS,
      dropTargetCount: DROPS.length,
    })
  })
})

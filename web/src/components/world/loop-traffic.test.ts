import { describe, expect, it } from 'vitest'
import { LOOP, haulLoop } from './layout'
import {
  LOOP_RING_INDEX,
  haulerTrackPerimeter,
  polylinePerimeter,
  sampleClosedLoop,
  strollCorridorPerimeter,
} from './loop-traffic'

describe('loop-traffic metrics', () => {
  it('builds a frozen null-prototype loop station ring with neighbor pointers', () => {
    expect(Object.getPrototypeOf(LOOP_RING_INDEX)).toBeNull()
    expect(Object.isFrozen(LOOP_RING_INDEX)).toBe(true)
    expect(Object.keys(LOOP_RING_INDEX)).toHaveLength(LOOP.length)
    expect(LOOP_RING_INDEX.template.clockwiseNext).toBe('memory')
    expect(LOOP_RING_INDEX.template.counterClockwisePrev).toBe('warden')
  })

  it('computes inner vs outer hauler lane perimeters and wraps loop sampling', () => {
    const fwd = haulerTrackPerimeter(false, 0.95)
    const rev = haulerTrackPerimeter(true, 0.95)
    expect(fwd).toBeCloseTo(200.4, 2)
    expect(rev).toBeCloseTo(215.6, 2)
    expect(rev - fwd).toBeCloseTo(16 * 0.95, 2)
    expect(strollCorridorPerimeter('nap', 'jam')).toBeGreaterThan(20)

    const loop = haulLoop(false, 0.95)
    const start = sampleClosedLoop(loop, 0)!
    const wrapped = sampleClosedLoop(loop, polylinePerimeter(loop, true))!
    expect(start.x).toBeCloseTo(wrapped.x, 3)
    expect(start.z).toBeCloseTo(wrapped.z, 3)
    expect(sampleClosedLoop(loop, Number.NaN)).toBeNull()
  })
})

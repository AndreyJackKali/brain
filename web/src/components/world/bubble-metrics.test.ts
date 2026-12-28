import { describe, expect, it } from 'vitest'
import {
  BUBBLE_CROWD_THRESHOLDS,
  BUBBLE_MAX_SECONDS,
  computeBubbleDurationSeconds,
  isBubbleCrowded,
  lookupBubbleThreshold,
  projectNdcToBubbleViewport,
  selectBubbleSlotIndex,
} from './bubble-metrics'

describe('bubble-metrics', () => {
  it('exposes frozen null-prototype crowding thresholds and reading durations', () => {
    expect(Object.getPrototypeOf(BUBBLE_CROWD_THRESHOLDS)).toBeNull()
    expect(Object.isFrozen(BUBBLE_CROWD_THRESHOLDS)).toBe(true)
    expect(lookupBubbleThreshold('__proto__')).toBeNull()
    expect(lookupBubbleThreshold('spawn')).toEqual({ x: 190, y: 74 })
    expect(lookupBubbleThreshold('tick')).toEqual({ x: 150, y: 54 })

    expect(computeBubbleDurationSeconds('   ')).toBe(0)
    expect(computeBubbleDurationSeconds('hello')).toBeCloseTo(2.6 + 5 * 0.07, 8)
    expect(computeBubbleDurationSeconds('x'.repeat(500))).toBe(BUBBLE_MAX_SECONDS)
  })

  it('projects in-frustum NDC coordinates and rejects clipped or invalid viewports', () => {
    expect(projectNdcToBubbleViewport(0, 0, 0.5, 1000, 600)).toEqual({ x: 500, y: 300 })
    expect(projectNdcToBubbleViewport(0.95, 0, 0.5, 1000, 600)).toBeNull()
    expect(projectNdcToBubbleViewport(0, 0.85, 0.5, 1000, 600)).toBeNull()
    expect(projectNdcToBubbleViewport(0, -0.75, 0.5, 1000, 600)).toBeNull()
    expect(projectNdcToBubbleViewport(0, 0, 1.01, 1000, 600)).toBeNull()
    expect(projectNdcToBubbleViewport(0, 0, 0, 0, 600)).toBeNull()
  })

  it('evaluates spawn/tick crowding boxes and Teeny least-remaining slot preemption', () => {
    const active = [{ x: 400, y: 200 }]
    expect(isBubbleCrowded({ x: 560, y: 240 }, active, 'spawn')).toBe(true)
    expect(isBubbleCrowded({ x: 560, y: 240 }, active, 'tick')).toBe(false)

    const fullSlots = [
      { occupied: true, left: 6.2 },
      { occupied: true, left: 1.4 },
      { occupied: true, left: 3.9 },
    ]
    expect(selectBubbleSlotIndex(fullSlots, 'worker')).toBe(-1)
    expect(selectBubbleSlotIndex(fullSlots, 'teeny')).toBe(1)
    expect(selectBubbleSlotIndex([{ occupied: true, left: 2 }, { occupied: false, left: 0 }], 'worker')).toBe(1)
  })
})

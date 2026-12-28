import { describe, expect, it } from 'vitest'
import { TEARS } from './story'
import {
  TEAR_CATALOG,
  nearestUnfoundTear,
  remainingTears,
  wardenAlertTransition,
} from './tear-compass'

describe('tear-compass selectors', () => {
  it('builds a frozen null-prototype tear catalog and filters valid remaining tears', () => {
    expect(Object.getPrototypeOf(TEAR_CATALOG)).toBeNull()
    expect(Object.isFrozen(TEAR_CATALOG)).toBe(true)
    expect(Object.keys(TEAR_CATALOG)).toHaveLength(TEARS.length)

    const left = remainingTears({ found: ['blueprint', 'blueprint', 'unknown', 'toString'] })
    expect(left).toHaveLength(TEARS.length - 1)
    expect(left.some((t) => t.id === 'blueprint')).toBe(false)
  })

  it('computes nearest unfound tear compass bearing, bridge hops, and alert transitions', () => {
    const bp = TEAR_CATALOG.blueprint
    const reading = nearestUnfoundTear({ found: [] }, bp.worldX, bp.worldZ - 2, 'core')
    expect(reading).not.toBeNull()
    expect(reading!.tear.id).toBe('blueprint')
    expect(reading!.distance).toBeCloseTo(2, 4)
    expect(reading!.bridgeHops).toBe(1)
    expect(nearestUnfoundTear({ found: TEARS.map((t) => t.id) }, 0, 0)).toBeNull()

    const woke = wardenAlertTransition({ found: ['blueprint'] }, { found: ['blueprint', 'files'] })
    expect(woke.wardensJustWoke).toBe(true)
    expect(woke.gateJustOpened).toBe(false)

    const opened = wardenAlertTransition(
      { found: ['blueprint', 'files', 'arrows', 'crate'] },
      { found: TEARS.map((t) => t.id) },
    )
    expect(opened.gateJustOpened).toBe(true)
  })
})

import { describe, expect, it } from 'vitest'
import { PLATFORMS } from './layout'
import {
  isInnerLoopTerrace,
  isValidTerrace,
  isWardenPatrolled,
  neighborsOfTerrace,
  shortestWalkHops,
  TERRACE_BY_ID,
  terracePropsSummary,
} from './terrace-topology'

describe('terrace-topology', () => {
  it('builds a frozen null-prototype terrace index covering all platforms', () => {
    expect(Object.getPrototypeOf(TERRACE_BY_ID)).toBeNull()
    expect(Object.isFrozen(TERRACE_BY_ID)).toBe(true)
    expect(Object.keys(TERRACE_BY_ID)).toHaveLength(PLATFORMS.length)
    expect(isValidTerrace('__proto__')).toBe(false)
    expect(isValidTerrace('constructor')).toBe(false)
    expect(isValidTerrace('home')).toBe(true)
  })

  it('distinguishes inner loop and warden-patrolled terraces from outer terraces', () => {
    expect(isInnerLoopTerrace('template')).toBe(true)
    expect(isInnerLoopTerrace('core')).toBe(false)
    expect(isWardenPatrolled('core')).toBe(true)
    expect(isWardenPatrolled('gate')).toBe(true)
    expect(isWardenPatrolled('play')).toBe(false)
    expect(isWardenPatrolled('__proto__')).toBe(false)
  })

  it('computes bridge neighbors, spans, and elevation deltas accurately', () => {
    const gateNeighbors = neighborsOfTerrace('gate')
    expect(gateNeighbors).toEqual([
      { neighbor: 'plan', axis: 'z', span: 9, elevationDelta: -1 },
    ])
    expect(neighborsOfTerrace('invalid')).toEqual([])
  })

  it('aggregates terrace prop counts, areas, and core-avoiding hop counts', () => {
    const homeProps = terracePropsSummary('home')!
    expect(Object.getPrototypeOf(homeProps.countsByKind)).toBeNull()
    expect(homeProps.totalProps).toBeGreaterThanOrEqual(15)
    expect(homeProps.countsByKind.bed).toBe(1)
    expect(homeProps.occupiedArea).toBeGreaterThan(30)
    expect(terracePropsSummary('__proto__')).toBeNull()

    // template -> act cannot shortcut through core (2 hops via core is forbidden; loop takes 4 hops)
    expect(shortestWalkHops('template', 'act')).toBe(4)
    expect(shortestWalkHops('core', 'act')).toBe(1)
    expect(shortestWalkHops('home', 'home')).toBe(0)
    expect(shortestWalkHops('home', 'nope')).toBeNull()
  })
})

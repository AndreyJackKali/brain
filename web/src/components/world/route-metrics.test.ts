import { describe, expect, it } from 'vitest'
import {
  polylineMaxTurnRadians,
  polylinePlanarDistance,
  polylineSpatialDistance,
  routeTerraceSequence,
  summarizeFootRoute,
} from './route-metrics'

describe('route-metrics', () => {
  it('computes planar distance, 3D spatial distance, and turn angles accurately', () => {
    const rightAngle: [number, number][] = [[0, 0], [3, 0], [3, 4]]
    expect(polylinePlanarDistance(rightAngle)).toBeCloseTo(7)
    expect(polylineMaxTurnRadians(rightAngle)).toBeCloseTo(Math.PI / 2)
    expect(polylinePlanarDistance([[1, 1]])).toBe(0)
    expect(polylineMaxTurnRadians([[0, 0], [1, 0]])).toBe(0)
  })

  it('summarizes a real walkable route across bridges including elevation gain', () => {
    // template (-26, 0, y=0) to plan (0, -26, y=2) via memory (-26, -26, y=1.5)
    const summary = summarizeFootRoute([-24, 0], [0, -24])
    expect(summary.reachable).toBe(true)
    expect(summary.waypoints.length).toBeGreaterThanOrEqual(2)
    expect(summary.planarDistance).toBeGreaterThan(30)
    expect(summary.spatialDistance).toBeGreaterThan(summary.planarDistance)
    expect(summary.terraces[0]).toBe('template')
    expect(summary.terraces[summary.terraces.length - 1]).toBe('plan')
  })

  it('returns unreachable summary for void or non-finite coordinates', () => {
    expect(summarizeFootRoute([500, 500], [0, 0]).reachable).toBe(false)
    expect(summarizeFootRoute([Number.NaN, 0], [0, 0]).reachable).toBe(false)
    expect(polylineSpatialDistance([[0, 0], [Number.NaN, 1]])).toBeNaN()
    expect(routeTerraceSequence([[-26, 0], [-25, 0], [0, -26]])).toEqual(['template', 'plan'])
  })
})

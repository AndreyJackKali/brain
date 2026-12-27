import { describe, expect, it } from 'vitest'
import { BALL_RADIUS, EMPTY_PURSE, PITCH, pickHat, roll, stranded, type Ball } from './activities'
import { byId } from './layout'

describe('activities roll goal-wall sub-stepping, non-finite ball guards, and EMPTY_PURSE immutability', () => {
  it('bounces a fast diagonal shot off the solid end-wall instead of tunneling a phantom goal past the post', () => {
    // Starts inside the pitch well south of the goal mouth (z = +3.0 > 1.9), crossing x = PITCH.line - BALL_RADIUS at z ~ +2.75.
    const ball: Ball = { x: PITCH.line - 0.55, z: byId.play.z + 3.0, vx: 10, vz: -25 }
    expect(roll(ball, 0.12)).toBe(false)
    expect(ball.x).toBeLessThanOrEqual(PITCH.line - BALL_RADIUS)
    expect(ball.vx).toBeLessThan(0)

    // A genuine fast shot straight into the goal mouth still scores cleanly.
    const goalShot: Ball = { x: PITCH.line - 0.8, z: byId.play.z, vx: 18, vz: 0 }
    expect(roll(goalShot, 0.12)).toBe(true)
  })

  it('guards non-finite ball coordinates/velocities in roll() and marks corrupted balls as stranded()', () => {
    const infBall: Ball = { x: byId.play.x, z: byId.play.z, vx: Number.POSITIVE_INFINITY, vz: 0 }
    expect(roll(infBall, 1000)).toBe(false)
    expect(Number.isNaN(infBall.vx)).toBe(false)
    expect(stranded(infBall)).toBe(true)
    expect(stranded({ x: Number.NaN, z: 0, vx: 2, vz: 2 })).toBe(true)
  })

  it('deep-freezes EMPTY_PURSE and deduplicates owned hats in pickHat()', () => {
    expect(Object.isFrozen(EMPTY_PURSE)).toBe(true)
    expect(Object.isFrozen(EMPTY_PURSE.owned)).toBe(true)
    expect(() => {
      EMPTY_PURSE.owned.push('crown')
    }).toThrow(TypeError)

    const dup = pickHat({ sparks: 10, owned: ['party', 'party'], wearing: null }, 'party')
    expect(dup.owned).toEqual(['party'])
    expect(dup.wearing).toBe('party')
  })
})

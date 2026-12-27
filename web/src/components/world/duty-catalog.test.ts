import { describe, expect, it } from 'vitest'
import { BEAT, DUTIES, TURN_SECONDS } from './day'
import {
  DUTY_BY_ID,
  dutiesForHand,
  dutiesOnPlatform,
  dutyWorldStand,
  fullBeatCycleSeconds,
  lookupDuty,
  summarizeBeatFrequencies,
} from './duty-catalog'
import { byId } from './layout'

describe('duty-catalog', () => {
  it('exposes a frozen null-prototype duty map safe against prototype keys', () => {
    expect(Object.getPrototypeOf(DUTY_BY_ID)).toBeNull()
    expect(Object.isFrozen(DUTY_BY_ID)).toBe(true)
    expect(lookupDuty('__proto__')).toBeNull()
    expect(lookupDuty('constructor')).toBeNull()
    expect(lookupDuty('toString')).toBeNull()
    expect(lookupDuty('wallet')).toBe(DUTIES.wallet)
  })

  it('indexes duties by platform and installed hand accurately', () => {
    expect(dutiesOnPlatform('shout')).toEqual(['x', 'telegram', 'mail', 'moltbook', 'gm'])
    expect(dutiesOnPlatform('home')).toEqual(['dream', 'mind', 'patch'])
    expect(dutiesForHand('slopcash')).toEqual(['wallet'])
    expect(dutiesForHand('babysit')).toEqual(['github'])
  })

  it('computes absolute world coordinates and asleep posture for a duty stand', () => {
    const dreamStand = dutyWorldStand('dream')
    expect(dreamStand).toEqual({
      id: 'dream',
      on: 'home',
      x: byId.home.x + DUTIES.dream.x,
      y: byId.home.y,
      z: byId.home.z + DUTIES.dream.z,
      yaw: DUTIES.dream.yaw,
      asleep: true,
      doing: 'asleep, dreaming',
    })
    expect(dutyWorldStand('unknown')).toBeNull()
  })

  it('summarizes beat frequencies, booked minutes, and full beat duration', () => {
    const shares = summarizeBeatFrequencies()
    expect(shares).toHaveLength(Object.keys(DUTIES).length)
    const turnSum = shares.reduce((acc, s) => acc + s.beatTurns, 0)
    expect(turnSum).toBe(BEAT.length)

    const xShare = shares.find((s) => s.id === 'x')!
    expect(xShare.beatTurns).toBe(3)
    expect(xShare.roundJobs).toEqual(['mentions-inbound', 'dms-inbound'])

    const evolveShare = shares.find((s) => s.id === 'evolve')!
    expect(evolveShare.bookedMinutesPerDay).toBe(120)
    expect(fullBeatCycleSeconds()).toBe(BEAT.length * TURN_SECONDS)
  })
})

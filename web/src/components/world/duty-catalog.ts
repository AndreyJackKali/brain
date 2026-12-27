import { BEAT, DUTIES, ROUNDS, SLOTS, TURN_SECONDS, type Duty, type DutyId } from './day'
import { byId, type PlatformId } from './layout'
import type { Hand } from './skills'

export interface DutyWorldStand {
  id: DutyId
  on: PlatformId
  x: number
  y: number
  z: number
  yaw: number
  asleep: boolean
  doing: string
}

export interface DutyBeatShare {
  id: DutyId
  beatTurns: number
  beatFraction: number
  bookedMinutesPerDay: number
  roundJobs: readonly string[]
}

const normZero = (n: number): number => (n === 0 ? 0 : n)

const DUTY_IDS = Object.freeze(Object.keys(DUTIES) as DutyId[])

export const DUTY_BY_ID: Readonly<Record<DutyId, Duty>> = (() => {
  const map = Object.create(null) as Record<DutyId, Duty>
  for (const id of DUTY_IDS) {
    map[id] = DUTIES[id]
  }
  return Object.freeze(map)
})()

export function lookupDuty(id: string): Duty | null {
  if (typeof id !== 'string' || !Object.hasOwn(DUTY_BY_ID, id)) return null
  return DUTY_BY_ID[id as DutyId]
}

export function dutiesOnPlatform(platformId: PlatformId): DutyId[] {
  if (typeof platformId !== 'string' || !Object.hasOwn(byId, platformId)) return []
  return DUTY_IDS.filter((id) => DUTY_BY_ID[id].on === platformId)
}

export function dutiesForHand(hand: Hand): DutyId[] {
  if (typeof hand !== 'string' || hand.length === 0) return []
  return DUTY_IDS.filter((id) => DUTY_BY_ID[id].hands.includes(hand))
}

export function dutyWorldStand(id: string): DutyWorldStand | null {
  const duty = lookupDuty(id)
  if (!duty) return null
  const platform = byId[duty.on]
  return {
    id: id as DutyId,
    on: duty.on,
    x: normZero(platform.x + duty.x),
    y: normZero(platform.y),
    z: normZero(platform.z + duty.z),
    yaw: normZero(duty.yaw),
    asleep: Boolean(duty.asleep),
    doing: duty.doing,
  }
}

export function summarizeBeatFrequencies(): DutyBeatShare[] {
  const totalTurns = BEAT.length
  return DUTY_IDS.map((id) => {
    const beatTurns = BEAT.filter((b) => b === id).length
    const bookedMinutesPerDay = SLOTS
      .filter((s) => s.duty === id && Number.isFinite(s.lasts) && s.lasts > 0)
      .reduce((acc, s) => acc + s.lasts, 0)
    const roundJobs = Object.freeze(ROUNDS.filter((r) => r.duty === id).map((r) => r.job))
    return {
      id,
      beatTurns,
      beatFraction: totalTurns > 0 ? beatTurns / totalTurns : 0,
      bookedMinutesPerDay,
      roundJobs,
    }
  })
}

export function fullBeatCycleSeconds(): number {
  return BEAT.length * TURN_SECONDS
}

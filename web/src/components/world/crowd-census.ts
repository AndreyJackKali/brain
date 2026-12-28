import { DUTIES, type DutyId } from './day'
import { keeperAt } from './fun'
import { byId, type PlatformId } from './layout'
import { HANDS, type Hand } from './skills'

export interface DutyStationEntry {
  readonly dutyId: DutyId
  readonly on: PlatformId
  readonly worldX: number
  readonly worldZ: number
  readonly yaw: number
  readonly asleep: boolean
  readonly hands: readonly Hand[]
  readonly screenLines: number
}

const buildDutyRoster = (): Readonly<{
  byDuty: Readonly<Record<DutyId, DutyStationEntry>>
  byPlatform: Readonly<Record<string, readonly DutyId[]>>
}> => {
  const byDuty = Object.create(null) as Record<DutyId, DutyStationEntry>
  const grouped = Object.create(null) as Record<string, DutyId[]>
  for (const id of Object.keys(DUTIES) as DutyId[]) {
    const d = DUTIES[id]
    const p = byId[d.on]
    byDuty[id] = Object.freeze({
      dutyId: id,
      on: d.on,
      worldX: Number((p.x + d.x).toFixed(4)),
      worldZ: Number((p.z + d.z).toFixed(4)),
      yaw: d.yaw,
      asleep: Boolean(d.asleep),
      hands: Object.freeze([...d.hands]),
      screenLines: d.screen.length,
    })
    if (!grouped[d.on]) grouped[d.on] = []
    grouped[d.on].push(id)
  }
  const byPlatform = Object.create(null) as Record<string, readonly DutyId[]>
  for (const key of Object.keys(grouped)) {
    byPlatform[key] = Object.freeze(grouped[key])
  }
  return Object.freeze({
    byDuty: Object.freeze(byDuty),
    byPlatform: Object.freeze(byPlatform),
  })
}

const ROSTER = buildDutyRoster()

export const DUTY_STATION_CATALOG = ROSTER.byDuty
export const DUTIES_BY_PLATFORM = ROSTER.byPlatform

export function sleepingDuties(): readonly DutyId[] {
  const out: DutyId[] = []
  for (const id of Object.keys(DUTY_STATION_CATALOG) as DutyId[]) {
    if (DUTY_STATION_CATALOG[id].asleep) out.push(id)
  }
  return Object.freeze(out)
}

export function dutiesUsingHand(hand: Hand): readonly DutyStationEntry[] {
  if (!Object.prototype.hasOwnProperty.call(HANDS, hand)) return Object.freeze([])
  const matches: DutyStationEntry[] = []
  for (const id of Object.keys(DUTY_STATION_CATALOG) as DutyId[]) {
    const entry = DUTY_STATION_CATALOG[id]
    if (entry.hands.includes(hand)) matches.push(entry)
  }
  return Object.freeze(matches)
}

export function goalKeeperPosition(clock: number): {
  readonly worldZ: number
  readonly lateralOffset: number
} {
  const worldZ = keeperAt(clock)
  return Object.freeze({
    worldZ: Number(worldZ.toFixed(4)),
    lateralOffset: Number((worldZ - byId.play.z).toFixed(4)),
  })
}

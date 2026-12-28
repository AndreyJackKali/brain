import { byId, groundAt, PROPS, type PlatformId } from './layout'
import { CAST_THOUGHTS, type CastId } from './story'

export const CAST_TALK_REACH = 2.1
export const PATCH_HEEL_DISTANCE = 2
export const PATCH_PAT_REACH = 2.4

export interface CastMemberSpot {
  id: CastId
  on: PlatformId
  x: number
  y: number
  z: number
  yaw: number
  reach: number
  prompt: string
  solid: boolean
  thoughtCount: number
}

const normZero = (n: number): number => (n === 0 ? 0 : n)

function buildCastRoster(): Readonly<Record<CastId, CastMemberSpot>> {
  const { studio, omen, home } = byId
  const basket = PROPS.find((p) => p.on === 'home' && p.kind === 'basket')
  const patchX = home.x + (basket ? basket.x : 7.4)
  const patchZ = home.z + (basket ? basket.z : 8.4)

  const entries: CastMemberSpot[] = [
    {
      id: 'senamakel',
      on: 'studio',
      x: normZero(studio.x + 1.2),
      y: normZero(groundAt(studio.x + 1.2, studio.z + 4.4) ?? studio.y),
      z: normZero(studio.z + 4.4),
      yaw: 1.5,
      reach: CAST_TALK_REACH,
      prompt: 'talk to senamakel',
      solid: true,
      thoughtCount: CAST_THOUGHTS.senamakel.length,
    },
    {
      id: 'drizzle',
      on: 'omen',
      x: normZero(omen.x + 0.4),
      y: normZero(groundAt(omen.x + 0.4, omen.z + 4.4) ?? omen.y),
      z: normZero(omen.z + 4.4),
      yaw: 2.1,
      reach: CAST_TALK_REACH,
      prompt: 'ask about tomorrow',
      solid: true,
      thoughtCount: CAST_THOUGHTS.drizzle.length,
    },
    {
      id: 'pixel',
      on: 'home',
      x: normZero(home.x + 3.6),
      y: normZero(groundAt(home.x + 3.6, home.z + 5) ?? home.y),
      z: normZero(home.z + 5),
      yaw: 2.6,
      reach: CAST_TALK_REACH,
      prompt: 'talk to Pixel',
      solid: true,
      thoughtCount: CAST_THOUGHTS.pixel.length,
    },
    {
      id: 'patch',
      on: 'home',
      x: normZero(patchX),
      y: normZero((groundAt(patchX, patchZ) ?? home.y) + 0.16),
      z: normZero(patchZ),
      yaw: -0.7,
      reach: PATCH_PAT_REACH,
      prompt: 'pat Patch',
      solid: false,
      thoughtCount: CAST_THOUGHTS.patch.length,
    },
  ]

  const map = Object.create(null) as Record<CastId, CastMemberSpot>
  for (const item of entries) {
    map[item.id] = Object.freeze(item)
  }
  return Object.freeze(map)
}

export const CAST_ROSTER = buildCastRoster()

export function lookupCastMember(id: string): CastMemberSpot | null {
  if (typeof id !== 'string' || !Object.hasOwn(CAST_ROSTER, id)) return null
  return CAST_ROSTER[id as CastId]
}

export function castThoughtAt(id: string, pick: number): string {
  if (typeof id !== 'string' || !Object.hasOwn(CAST_THOUGHTS, id)) return ''
  const list = CAST_THOUGHTS[id as CastId]
  if (list.length === 0) return ''
  const idx = Number.isFinite(pick) ? ((Math.floor(pick) % list.length) + list.length) % list.length : 0
  return list[idx]
}

export function canPatPatchFrom(px: number, pz: number, dogX = CAST_ROSTER.patch.x, dogZ = CAST_ROSTER.patch.z): boolean {
  if (!Number.isFinite(px) || !Number.isFinite(pz) || !Number.isFinite(dogX) || !Number.isFinite(dogZ)) return false
  return Math.hypot(px - dogX, pz - dogZ) <= PATCH_PAT_REACH
}

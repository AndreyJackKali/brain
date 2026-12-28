import { HATS, type HatId } from './activities'
import { FIRST_LOOK, SKINS, SUITS, type Look } from './bodies'

export const BASE_MASCOT_BLOB_HEIGHT = 1.84

export interface PaletteSwatch {
  name: string
  hex: string
}

export interface DescribedLook {
  skinName: string
  skinHex: string
  suitName: string
  suitHex: string
  isDefaultLook: boolean
}

export const SKIN_BY_NAME: Readonly<Record<string, PaletteSwatch>> = (() => {
  const map = Object.create(null) as Record<string, PaletteSwatch>
  for (const [name, hex] of SKINS) {
    map[name.toLowerCase()] = Object.freeze({ name, hex })
  }
  return Object.freeze(map)
})()

export const SUIT_BY_NAME: Readonly<Record<string, PaletteSwatch>> = (() => {
  const map = Object.create(null) as Record<string, PaletteSwatch>
  for (const [name, hex] of SUITS) {
    map[name.toLowerCase()] = Object.freeze({ name, hex })
  }
  return Object.freeze(map)
})()

export const HAT_BLOB_LIFT: Readonly<Record<HatId, number>> = (() => {
  const map = Object.create(null) as Record<HatId, number>
  const lifts: Record<HatId, number> = {
    party: 0.72,
    hard: 0.24,
    phones: 0.06,
    top: 0.6,
    halo: 0.05,
    crown: 0.36,
  }
  for (const hat of HATS) {
    map[hat.id] = lifts[hat.id]
  }
  return Object.freeze(map)
})()

export function lookupSkinSwatch(name: string): PaletteSwatch | null {
  if (typeof name !== 'string') return null
  const key = name.trim().toLowerCase()
  return Object.hasOwn(SKIN_BY_NAME, key) ? SKIN_BY_NAME[key] : null
}

export function lookupSuitSwatch(name: string): PaletteSwatch | null {
  if (typeof name !== 'string') return null
  const key = name.trim().toLowerCase()
  return Object.hasOwn(SUIT_BY_NAME, key) ? SUIT_BY_NAME[key] : null
}

export function computeMascotBlobHeight(hatId: string | null | undefined): number {
  if (typeof hatId !== 'string' || !Object.hasOwn(HAT_BLOB_LIFT, hatId)) {
    return BASE_MASCOT_BLOB_HEIGHT
  }
  return Number((BASE_MASCOT_BLOB_HEIGHT + HAT_BLOB_LIFT[hatId as HatId]).toFixed(4))
}

export function describeLook(look: Partial<Look> | null | undefined): DescribedLook {
  const skinMatch = SKINS.find(([, hex]) => hex === look?.skin) ?? SKINS[0]
  const suitMatch = SUITS.find(([, hex]) => hex === look?.suit) ?? SUITS[0]
  return Object.freeze({
    skinName: skinMatch[0],
    skinHex: skinMatch[1],
    suitName: suitMatch[0],
    suitHex: suitMatch[1],
    isDefaultLook: skinMatch[1] === FIRST_LOOK.skin && suitMatch[1] === FIRST_LOOK.suit,
  })
}

export function summarizeDisguiseCombinations() {
  const baseLooks = SKINS.length * SUITS.length
  return Object.freeze({
    skinCount: SKINS.length,
    suitCount: SUITS.length,
    hatCount: HATS.length,
    baseDisguiseCount: baseLooks,
    hattedAndBareDisguiseCount: baseLooks * (HATS.length + 1),
  })
}

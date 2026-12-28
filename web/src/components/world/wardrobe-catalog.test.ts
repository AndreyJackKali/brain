import { describe, expect, it } from 'vitest'
import { HATS } from './activities'
import { FIRST_LOOK, SKINS, SUITS } from './bodies'
import {
  BASE_MASCOT_BLOB_HEIGHT,
  computeMascotBlobHeight,
  describeLook,
  HAT_BLOB_LIFT,
  lookupSkinSwatch,
  lookupSuitSwatch,
  SKIN_BY_NAME,
  SUIT_BY_NAME,
  summarizeDisguiseCombinations,
} from './wardrobe-catalog'

describe('wardrobe-catalog', () => {
  it('exposes frozen null-prototype skin, suit, and hat-lift catalogs', () => {
    expect(Object.getPrototypeOf(SKIN_BY_NAME)).toBeNull()
    expect(Object.getPrototypeOf(SUIT_BY_NAME)).toBeNull()
    expect(Object.getPrototypeOf(HAT_BLOB_LIFT)).toBeNull()
    expect(Object.isFrozen(SKIN_BY_NAME)).toBe(true)
    expect(lookupSkinSwatch('__proto__')).toBeNull()
    expect(lookupSuitSwatch('constructor')).toBeNull()
    expect(lookupSkinSwatch('Teal')?.hex).toBe('#19c8b4')
    expect(lookupSuitSwatch('Plum')?.hex).toBe('#5b2468')
  })

  it('computes mascot blob clearance per hat and falls back cleanly on unknown ids', () => {
    expect(computeMascotBlobHeight(null)).toBe(BASE_MASCOT_BLOB_HEIGHT)
    expect(computeMascotBlobHeight('toString')).toBe(BASE_MASCOT_BLOB_HEIGHT)
    expect(computeMascotBlobHeight('party')).toBeCloseTo(2.56, 4)
    expect(computeMascotBlobHeight('crown')).toBeCloseTo(2.2, 4)
  })

  it('describes valid or fallback looks and counts total disguise permutations', () => {
    expect(describeLook(FIRST_LOOK)).toEqual({
      skinName: 'Pink',
      skinHex: FIRST_LOOK.skin,
      suitName: 'Navy',
      suitHex: FIRST_LOOK.suit,
      isDefaultLook: true,
    })
    const custom = describeLook({ skin: '#1f6dff', suit: '#b08d5a' })
    expect(custom.skinName).toBe('Blue')
    expect(custom.suitName).toBe('Sand')
    expect(custom.isDefaultLook).toBe(false)

    expect(describeLook({ skin: '#000000', suit: 'bad' }).isDefaultLook).toBe(true)
    expect(summarizeDisguiseCombinations()).toEqual({
      skinCount: SKINS.length,
      suitCount: SUITS.length,
      hatCount: HATS.length,
      baseDisguiseCount: SKINS.length * SUITS.length,
      hattedAndBareDisguiseCount: SKINS.length * SUITS.length * (HATS.length + 1),
    })
  })
})

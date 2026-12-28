import { describe, expect, it } from 'vitest'
import { WAVES } from './materials'
import {
  combineActiveCodeWaves,
  evaluateCodeWaveRing,
  glslSmoothstep,
  lookupMaterialProfile,
  MATERIAL_PROFILE_BY_NAME,
} from './material-catalog'

describe('material-catalog', () => {
  it('exposes a frozen null-prototype render profile map matching Batch shadow and glass rules', () => {
    expect(Object.getPrototypeOf(MATERIAL_PROFILE_BY_NAME)).toBeNull()
    expect(Object.isFrozen(MATERIAL_PROFILE_BY_NAME)).toBe(true)
    expect(lookupMaterialProfile('__proto__')).toBeNull()
    expect(lookupMaterialProfile('constructor')).toBeNull()

    expect(lookupMaterialProfile('block')?.instancedScatter).toBe(true)
    expect(lookupMaterialProfile('glow')).toMatchObject({
      castShadow: false,
      receiveShadow: false,
      emissiveGlow: true,
      renderOrder: 0,
    })
    expect(lookupMaterialProfile('glass')).toMatchObject({
      castShadow: false,
      receiveShadow: true,
      transparent: true,
      renderOrder: 2,
    })
  })

  it('evaluates GLSL smoothstep and code-wave ring envelopes capped at WAVES slots', () => {
    expect(glslSmoothstep(0, 1, 0.5)).toBeCloseTo(0.5, 8)
    expect(evaluateCodeWaveRing(10, -1, 1)).toEqual({ seen: 0, edge: 0 })

    const front = evaluateCodeWaveRing(4.85, 5.0, 1)
    expect(front.edge).toBeCloseTo(1, 5)
    expect(front.seen).toBeGreaterThan(0)

    const plateau = evaluateCodeWaveRing(2.0, 5.0, 0.8)
    expect(plateau.seen).toBeCloseTo(0.8, 5)
    expect(plateau.edge).toBe(0)

    const farBehind = evaluateCodeWaveRing(0, 14, 1)
    expect(farBehind.seen).toBe(0)

    expect(WAVES).toBe(4)
    const combined = combineActiveCodeWaves([
      { distanceFromOrigin: 10, waveRadius: 2, fade: 1 },
      { distanceFromOrigin: 4.85, waveRadius: 5, fade: 0.75 },
    ])
    expect(combined.edge).toBeCloseTo(0.75, 5)
  })
})

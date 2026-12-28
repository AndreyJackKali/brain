import { WAVES, type MaterialName } from './materials'

export interface MaterialRenderProfile {
  name: MaterialName
  castShadow: boolean
  receiveShadow: boolean
  transparent: boolean
  emissiveGlow: boolean
  instancedScatter: boolean
  renderOrder: number
}

export interface WaveShaderSample {
  seen: number
  edge: number
}

const MATERIAL_NAMES: readonly MaterialName[] = [
  'block',
  'stone',
  'wood',
  'metal',
  'cloth',
  'skin',
  'gloss',
  'glow',
  'leaf',
  'glass',
]

export const MATERIAL_PROFILE_BY_NAME: Readonly<Record<MaterialName, MaterialRenderProfile>> = (() => {
  const map = Object.create(null) as Record<MaterialName, MaterialRenderProfile>
  for (const name of MATERIAL_NAMES) {
    map[name] = Object.freeze({
      name,
      castShadow: name !== 'glow' && name !== 'glass',
      receiveShadow: name !== 'glow',
      transparent: name === 'glass',
      emissiveGlow: name === 'glow',
      instancedScatter: name === 'block',
      renderOrder: name === 'glass' ? 2 : 0,
    })
  }
  return Object.freeze(map)
})()

export function lookupMaterialProfile(name: string): MaterialRenderProfile | null {
  if (typeof name !== 'string' || !Object.hasOwn(MATERIAL_PROFILE_BY_NAME, name)) return null
  return MATERIAL_PROFILE_BY_NAME[name as MaterialName]
}

export function glslSmoothstep(edge0: number, edge1: number, x: number): number {
  if (!Number.isFinite(edge0) || !Number.isFinite(edge1) || !Number.isFinite(x) || edge0 === edge1) {
    return 0
  }
  const t = Math.max(0, Math.min(1, (x - edge0) / (edge1 - edge0)))
  return t * t * (3 - 2 * t)
}

/** Mirrors the FRAGMENT_TAIL code-wave ring intensity in materials.ts for one wave or up to WAVES concurrent rings. */
export function evaluateCodeWaveRing(distanceFromOrigin: number, waveRadius: number, fade: number): WaveShaderSample {
  if (
    !Number.isFinite(distanceFromOrigin) ||
    !Number.isFinite(waveRadius) ||
    !Number.isFinite(fade) ||
    waveRadius < 0 ||
    fade <= 0
  ) {
    return { seen: 0, edge: 0 }
  }
  const clampedFade = Math.max(0, Math.min(1, fade))
  const gone = waveRadius - Math.max(0, distanceFromOrigin)
  const seen = glslSmoothstep(0.0, 0.8, gone) * glslSmoothstep(13.0, 5.0, gone) * clampedFade
  const edge = glslSmoothstep(0.0, 0.15, gone) * glslSmoothstep(0.7, 0.15, gone) * clampedFade
  return { seen, edge }
}

export function combineActiveCodeWaves(
  samples: readonly { distanceFromOrigin: number; waveRadius: number; fade: number }[],
): WaveShaderSample {
  let seen = 0
  let edge = 0
  const limit = Math.min(WAVES, samples.length)
  for (let i = 0; i < limit; i++) {
    const cur = evaluateCodeWaveRing(samples[i].distanceFromOrigin, samples[i].waveRadius, samples[i].fade)
    if (cur.seen > seen) seen = cur.seen
    if (cur.edge > edge) edge = cur.edge
  }
  return { seen, edge }
}

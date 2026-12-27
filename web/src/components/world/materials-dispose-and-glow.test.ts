import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { awaken, buildMaterials, disposeMaterials, type Shared } from './materials'

function makeShared(): Shared {
  return {
    uTime: { value: 0 },
    uAwake: { value: 0 },
    uGlyphs: { value: new THREE.Texture() },
    uWave: { value: Array.from({ length: 4 }, () => new THREE.Vector4(0, 0, 0, -1)) },
    uWaveFade: { value: [0, 0, 0, 0] },
  }
}

describe('awaken glowing toggle and disposeMaterials GPU cleanup', () => {
  it('removes injected emissive vertex-colour multiplication when glowing is toggled back to false', () => {
    const mat = new THREE.MeshStandardMaterial()
    const shared = makeShared()
    awaken(mat, shared, false, true)

    const shader: THREE.WebGLProgramParametersWithUniforms = {
      uniforms: {},
      vertexShader: THREE.ShaderLib.standard.vertexShader,
      fragmentShader: THREE.ShaderLib.standard.fragmentShader,
    } as THREE.WebGLProgramParametersWithUniforms

    mat.onBeforeCompile(shader, {} as THREE.WebGLRenderer)
    expect(shader.fragmentShader).toContain('totalEmissiveRadiance*=vColor.rgb;')

    awaken(mat, shared, false, false)
    expect(mat.customProgramCacheKey()).toContain('awaken-false-false')
    mat.onBeforeCompile(shader, {} as THREE.WebGLRenderer)
    expect(shader.fragmentShader).not.toContain('totalEmissiveRadiance*=vColor.rgb;')
    expect(shader.fragmentShader).toContain('#include <emissivemap_fragment>')
  })

  it('disposes all 10 materials, all shared procedural DataTextures once each, and optional uGlyphs texture', () => {
    const shared = makeShared()
    const palette = buildMaterials(shared)
    const matSpies = Object.values(palette).map((m) => vi.spyOn(m, 'dispose'))
    const textures = new Set<THREE.Texture>([shared.uGlyphs.value])
    for (const mat of Object.values(palette)) {
      for (const val of Object.values(mat)) {
        if (val instanceof THREE.Texture) textures.add(val)
      }
    }
    expect(textures.size).toBe(16)
    const texSpies = [...textures].map((t) => vi.spyOn(t, 'dispose'))

    disposeMaterials(palette, shared)

    for (const spy of matSpies) expect(spy).toHaveBeenCalledTimes(1)
    for (const spy of texSpies) expect(spy).toHaveBeenCalledTimes(1)
    expect(() => disposeMaterials(null, null)).not.toThrow()
  })
})

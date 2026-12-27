import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { awaken, type Shared } from './materials'

function makeShared(time = 0): Shared {
  return {
    uTime: { value: time },
    uAwake: { value: 0 },
    uGlyphs: { value: new THREE.Texture() },
    uWave: { value: Array.from({ length: 4 }, () => new THREE.Vector4(0, 0, 0, -1)) },
    uWaveFade: { value: [0, 0, 0, 0] },
  }
}

describe('awaken idempotence', () => {
  it('injects GLSL declarations only once and updates flags and cache key cleanly when awaken is called repeatedly', () => {
    const mat = new THREE.MeshStandardMaterial()
    const baseHook = vi.fn()
    mat.onBeforeCompile = baseHook
    mat.customProgramCacheKey = () => 'base'

    const s1 = makeShared(1)
    const s2 = makeShared(2)
    awaken(mat, s1, true, false)
    awaken(mat, s2, false, true)

    expect(mat.defines && 'SCATTER' in mat.defines).toBeFalsy()
    expect(mat.customProgramCacheKey()).toBe('base:awaken-false-true')

    const shader: THREE.WebGLProgramParametersWithUniforms = {
      uniforms: {},
      vertexShader: THREE.ShaderLib.standard.vertexShader,
      fragmentShader: THREE.ShaderLib.standard.fragmentShader,
    } as THREE.WebGLProgramParametersWithUniforms

    mat.onBeforeCompile(shader, {} as THREE.WebGLRenderer)
    mat.onBeforeCompile(shader, {} as THREE.WebGLRenderer)

    expect(baseHook).toHaveBeenCalledTimes(2)
    expect(shader.uniforms.uTime).toBe(s2.uTime)
    expect(shader.vertexShader.match(/varying vec3 vWorldAt;/g)).toHaveLength(1)
    expect(shader.fragmentShader.match(/float codeInk\(vec2 uv, float time\)/g)).toHaveLength(1)
    expect(shader.fragmentShader.match(/totalEmissiveRadiance\*=vColor\.rgb;/g)).toHaveLength(1)
  })
})

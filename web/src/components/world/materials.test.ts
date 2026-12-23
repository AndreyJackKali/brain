import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { awaken, type Shared } from './materials'

function makeShared(): Shared {
  return {
    uTime: { value: 0 },
    uAwake: { value: 0 },
    uGlyphs: { value: new THREE.Texture() },
    uWave: { value: Array.from({ length: 4 }, () => new THREE.Vector4(0, 0, 0, -1)) },
    uWaveFade: { value: [0, 0, 0, 0] },
  }
}

function compileShader(mat: THREE.MeshStandardMaterial) {
  const shader: THREE.WebGLProgramParametersWithUniforms = {
    uniforms: {},
    vertexShader: THREE.ShaderLib.standard.vertexShader,
    fragmentShader: THREE.ShaderLib.standard.fragmentShader,
  } as THREE.WebGLProgramParametersWithUniforms
  mat.onBeforeCompile(shader, {} as THREE.WebGLRenderer)
  return shader
}

describe('awaken', () => {
  it('guards scattered UV offsets with USE_MAP, USE_NORMALMAP, and USE_ROUGHNESSMAP', () => {
    const mat = awaken(new THREE.MeshStandardMaterial(), makeShared(), true)
    const shader = compileShader(mat)
    expect(shader.vertexShader).toMatch(/#ifdef USE_MAP[\s\S]*vMapUv\+=away;[\s\S]*#endif/)
    expect(shader.vertexShader).toMatch(/#ifdef USE_NORMALMAP[\s\S]*vNormalMapUv\+=away;[\s\S]*#endif/)
    expect(shader.vertexShader).toMatch(/#ifdef USE_ROUGHNESSMAP[\s\S]*vRoughnessMapUv\+=away;[\s\S]*#endif/)
  })

  it('preserves #include <emissivemap_fragment> and guards vColor with #ifdef USE_COLOR when glowing', () => {
    const mat = awaken(new THREE.MeshStandardMaterial(), makeShared(), false, true)
    const shader = compileShader(mat)
    expect(shader.fragmentShader).toContain('#include <emissivemap_fragment>')
    expect(shader.fragmentShader).toMatch(/#ifdef USE_COLOR[\s\S]*totalEmissiveRadiance\*=vColor\.rgb;[\s\S]*#endif/)
  })

  it('chains pre-existing onBeforeCompile hooks and customProgramCacheKey instead of overwriting them', () => {
    const mat = new THREE.MeshStandardMaterial()
    const prevCompile = vi.fn((shader: THREE.WebGLProgramParametersWithUniforms) => {
      shader.uniforms.uCustom = { value: 42 }
    })
    mat.onBeforeCompile = prevCompile
    mat.customProgramCacheKey = () => 'custom-base'

    awaken(mat, makeShared(), true, true)
    const shader = compileShader(mat)

    expect(prevCompile).toHaveBeenCalledTimes(1)
    expect(shader.uniforms.uCustom).toEqual({ value: 42 })
    expect(shader.uniforms.uTime).toBeDefined()
    expect(mat.customProgramCacheKey()).toContain('custom-base')
    expect(mat.customProgramCacheKey()).toContain('awaken-true-true')
  })

  it('produces distinct cache keys for distinct pre-existing onBeforeCompile hooks when keeping Three default customProgramCacheKey', () => {
    const shared = makeShared()
    const matA = new THREE.MeshStandardMaterial()
    matA.onBeforeCompile = (shader) => {
      shader.uniforms.uVariantA = { value: 1 }
    }
    const matB = new THREE.MeshStandardMaterial()
    matB.onBeforeCompile = (shader) => {
      shader.uniforms.uVariantB = { value: 2 }
    }

    awaken(matA, shared, false, false)
    awaken(matB, shared, false, false)

    const keyA = matA.customProgramCacheKey()
    const keyB = matB.customProgramCacheKey()
    expect(keyA).not.toBe(keyB)
    expect(keyA).toContain('uVariantA')
    expect(keyB).toContain('uVariantB')
  })
})

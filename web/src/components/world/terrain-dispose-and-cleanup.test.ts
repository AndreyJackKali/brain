import * as THREE from 'three'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Batch } from './kit'
import { buildMaterials, sharedUniforms } from './materials'
import { buildTerrain } from './terrain'

function mockCanvas() {
  const makeCtx = () => ({
    clearRect: vi.fn(),
    fillRect: vi.fn(),
    fillText: vi.fn(),
    strokeRect: vi.fn(),
    drawImage: vi.fn(),
    beginPath: vi.fn(),
    moveTo: vi.fn(),
    lineTo: vi.fn(),
    arc: vi.fn(),
    ellipse: vi.fn(),
    bezierCurveTo: vi.fn(),
    rect: vi.fn(),
    clip: vi.fn(),
    translate: vi.fn(),
    rotate: vi.fn(),
    fill: vi.fn(),
    stroke: vi.fn(),
    save: vi.fn(),
    restore: vi.fn(),
    createLinearGradient: vi.fn(() => ({ addColorStop: vi.fn() })),
    fillStyle: '',
    strokeStyle: '',
    globalAlpha: 1,
    lineWidth: 1,
    lineCap: 'butt',
    font: '',
    textAlign: 'start',
    textBaseline: 'alphabetic',
  })
  vi.stubGlobal('document', {
    createElement: vi.fn(() => ({ width: 0, height: 0, getContext: () => makeCtx() })),
  })
}

const FONTS = { display: 'sans-serif', mono: 'monospace' }

describe('buildTerrain batch cleanup and GPU resource disposal', () => {
  beforeEach(() => mockCanvas())
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('disposes all intermediate platform and gate door Batch buffers during buildTerrain()', () => {
    const batchDispose = vi.spyOn(Batch.prototype, 'dispose')
    const shared = sharedUniforms()
    buildTerrain(buildMaterials(shared), shared, FONTS)
    // 21 platform batches + 2 gate door leaf batches = 23 Batch instances cleaned up immediately after merging.
    expect(batchDispose).toHaveBeenCalledTimes(23)
  })

  it('disposes owned board textures, geometries, and materials idempotently without disposing caller materials', () => {
    const shared = sharedUniforms()
    const materials = buildMaterials(shared)
    const callerMatDispose = vi.spyOn(materials.metal, 'dispose')
    const glyphDispose = vi.spyOn(shared.uGlyphs.value, 'dispose')

    const scene = new THREE.Scene()
    const terrain = buildTerrain(materials, shared, FONTS)
    scene.add(terrain.group)

    const texDispose = vi.spyOn(THREE.CanvasTexture.prototype, 'dispose')
    const geoDispose = vi.spyOn(THREE.BufferGeometry.prototype, 'dispose')
    const matDispose = vi.spyOn(THREE.Material.prototype, 'dispose')

    terrain.dispose()
    const texCalls = texDispose.mock.calls.length
    const geoCalls = geoDispose.mock.calls.length
    const matCalls = matDispose.mock.calls.length

    expect(scene.children).toHaveLength(0)
    expect(texCalls).toBeGreaterThanOrEqual(40)
    expect(geoCalls).toBeGreaterThanOrEqual(50)
    expect(matCalls).toBeGreaterThanOrEqual(45)
    expect(callerMatDispose).not.toHaveBeenCalled()
    expect(glyphDispose).not.toHaveBeenCalled()

    // Second call is an idempotent no-op.
    terrain.dispose()
    expect(texDispose).toHaveBeenCalledTimes(texCalls)
    expect(geoDispose).toHaveBeenCalledTimes(geoCalls)
    expect(matDispose).toHaveBeenCalledTimes(matCalls)
  })
})

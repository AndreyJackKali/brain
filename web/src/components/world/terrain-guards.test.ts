import * as THREE from 'three'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PROPS } from './layout'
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

describe('buildTerrain guards', () => {
  beforeEach(() => mockCanvas())
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('disposes temporary plant ConeGeometries and conduit ribbon BufferGeometries during buildTerrain()', () => {
    const coneDispose = vi.spyOn(THREE.ConeGeometry.prototype, 'dispose')
    const bufDispose = vi.spyOn(THREE.BufferGeometry.prototype, 'dispose')
    const shared = sharedUniforms()
    buildTerrain(buildMaterials(shared), shared, FONTS)

    const plantCount = PROPS.filter((p) => p.kind === 'plant').length
    expect(plantCount).toBeGreaterThan(0)
    // Each plant builds 1 base blade + 17 cloned blades = 18 temporary ConeGeometry instances.
    expect(coneDispose).toHaveBeenCalledTimes(plantCount * 18)
    // Temporary ribbon BufferGeometries (>10 conduit segments) are also disposed after merging.
    expect(bufDispose.mock.calls.length).toBeGreaterThanOrEqual(12)
  })

  it('guards non-array and malformed tuple entries in terrain.say() without throwing', () => {
    const shared = sharedUniforms()
    const terrain = buildTerrain(buildMaterials(shared), shared, FONTS)
    expect(() => terrain.say(null as unknown as [string, string][])).not.toThrow()
    expect(() =>
      terrain.say([null as unknown as [string, string], ['valid line', '#8dffb0'], [123 as unknown as string, '#fff']]),
    ).not.toThrow()
  })
})

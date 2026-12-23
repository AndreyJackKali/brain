import * as THREE from 'three'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { byId } from './layout'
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

describe('buildTerrain', () => {
  beforeEach(() => mockCanvas())
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('clamps door(open) to [0, 1], guards NaN, and disposes temporary sign textures on transitions', () => {
    const disposeSpy = vi.spyOn(THREE.CanvasTexture.prototype, 'dispose')
    const shared = sharedUniforms()
    const terrain = buildTerrain(buildMaterials(shared), shared, FONTS)
    const gate = byId.gate

    // Locate the two door leaf groups positioned at gate.x +- 1.19.
    const leaves = terrain.group.children.filter(
      (c) => Math.abs(c.position.y - gate.y) < 1e-6 && Math.abs(Math.abs(c.position.x - gate.x) - 1.19) < 1e-6,
    )
    expect(leaves).toHaveLength(2)
    leaves.sort((a, b) => a.position.x - b.position.x)

    // Initial door(0) should be a no-op (no wasted repaint/texture allocation).
    const beforeDisposes = disposeSpy.mock.calls.length
    terrain.door(0)
    expect(disposeSpy.mock.calls.length).toBe(beforeDisposes)

    // Opening beyond 1 clamps to 1 and disposes the temporary signBoard texture.
    terrain.door(2.5)
    expect(leaves[0].position.x).toBeCloseTo(gate.x - 1.19 - 2.3)
    expect(leaves[1].position.x).toBeCloseTo(gate.x + 1.19 + 2.3)
    expect(disposeSpy.mock.calls.length).toBe(beforeDisposes + 1)

    // Negative and NaN values clamp to 0 (closed), never overlapping leaves or producing NaN, and dispose temp sign.
    terrain.door(-0.5)
    expect(leaves[0].position.x).toBeCloseTo(gate.x - 1.19)
    expect(leaves[1].position.x).toBeCloseTo(gate.x + 1.19)
    expect(disposeSpy.mock.calls.length).toBe(beforeDisposes + 2)

    terrain.door(Number.NaN)
    expect(Number.isFinite(leaves[0].position.x)).toBe(true)
    expect(leaves[0].position.x).toBeCloseTo(gate.x - 1.19)
  })

  it('clamps awake and guards non-finite inputs in tick() without NaN transforms or out-of-gamut colors', () => {
    const shared = sharedUniforms()
    const terrain = buildTerrain(buildMaterials(shared), shared, FONTS)
    const heart = terrain.group.children.find(
      (c): c is THREE.Mesh => c instanceof THREE.Mesh && c.material instanceof THREE.MeshPhysicalMaterial,
    )
    expect(heart).toBeDefined()
    const mat = heart!.material as THREE.MeshPhysicalMaterial

    terrain.tick(Number.NaN, Number.NaN)
    expect(Number.isFinite(heart!.position.y)).toBe(true)
    expect(Number.isFinite(mat.emissive.r)).toBe(true)

    terrain.tick(1, 5)
    const atOne = new THREE.Color('#1dff7a')
    expect(mat.emissive.r).toBeCloseTo(atOne.r)
    expect(mat.emissive.g).toBeCloseTo(atOne.g)
    expect(mat.emissive.b).toBeCloseTo(atOne.b)

    terrain.tick(1, -2)
    const atZero = new THREE.Color('#1b9dff')
    expect(mat.emissive.r).toBeCloseTo(atZero.r)
    expect(mat.emissive.g).toBeCloseTo(atZero.g)
    expect(mat.emissive.b).toBeCloseTo(atZero.b)
  })
})

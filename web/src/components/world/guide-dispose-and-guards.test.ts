import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createGuide } from './guide'

function mockCanvas() {
  const ctx = { font: '', textAlign: '', textBaseline: '', fillStyle: '', fillText: vi.fn() }
  vi.stubGlobal('document', {
    createElement: vi.fn(() => ({ width: 0, height: 0, getContext: vi.fn(() => ctx) })),
  })
}

const FONTS = { display: 'sans-serif', mono: 'monospace' }

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('createGuide post-dispose guards and sRGB canvas map', () => {
  it('tags the question-mark canvas texture with SRGBColorSpace', () => {
    mockCanvas()
    const scene = new THREE.Scene()
    const guide = createGuide({ scene, fonts: FONTS, open: vi.fn() })
    const mat = (scene.children[0] as THREE.Mesh).material as THREE.MeshBasicMaterial
    expect(mat.map?.colorSpace).toBe(THREE.SRGBColorSpace)
    guide.dispose()
  })

  it('clears spots, blocks stale spot callbacks, and prevents seen/material mutations after dispose', () => {
    mockCanvas()
    const scene = new THREE.Scene()
    const open = vi.fn()
    const guide = createGuide({ scene, fonts: FONTS, open })
    guide.see('me')
    const staleSpot = guide.spots()[0]

    guide.dispose()

    expect(guide.spots()).toEqual([])
    staleSpot.act()
    expect(open).not.toHaveBeenCalled()
    expect(guide.see('tiny')).toEqual(['me'])
    guide.load(['tiny', 'x'])
    expect(guide.see('x')).toEqual(['me'])
  })
})

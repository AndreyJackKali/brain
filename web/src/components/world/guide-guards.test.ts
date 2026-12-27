import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { TOPICS, type TopicId } from './about'
import { createGuide } from './guide'
import { byId } from './layout'

function mockCanvas() {
  const ctx = { font: '', textAlign: '', textBaseline: '', fillStyle: '', fillText: vi.fn() }
  vi.stubGlobal('document', {
    createElement: vi.fn(() => ({ width: 0, height: 0, getContext: vi.fn(() => ctx) })),
  })
}

const FONTS = { display: 'sans-serif', mono: 'monospace' }

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('createGuide guards', () => {
  it('places question marks at their platform stand height immediately before tick() runs', () => {
    mockCanvas()
    const scene = new THREE.Scene()
    createGuide({ scene, fonts: FONTS, open: vi.fn() })
    TOPICS.forEach((topic, i) => {
      expect(scene.children[i].position.y).toBeCloseTo(byId[topic.on].y + 1.95)
    })
  })

  it('tolerates corrupt non-array values passed to load() without throwing', () => {
    mockCanvas()
    const scene = new THREE.Scene()
    const guide = createGuide({ scene, fonts: FONTS, open: vi.fn() })
    guide.see('me')
    for (const bad of [null, undefined, 'me', { seen: ['me'] }, 42]) {
      expect(() => guide.load(bad as unknown as TopicId[])).not.toThrow()
    }
    expect(guide.see('tiny')).toEqual(['tiny'])
  })

  it('detaches marks and disposes shared geometry, texture, and materials once in dispose()', () => {
    mockCanvas()
    const geoDispose = vi.spyOn(THREE.PlaneGeometry.prototype, 'dispose')
    const texDispose = vi.spyOn(THREE.CanvasTexture.prototype, 'dispose')
    const matDispose = vi.spyOn(THREE.MeshBasicMaterial.prototype, 'dispose')
    const scene = new THREE.Scene()
    const guide = createGuide({ scene, fonts: FONTS, open: vi.fn() }) as ReturnType<typeof createGuide> & {
      dispose?: () => void
    }
    expect(typeof guide.dispose).toBe('function')
    guide.dispose!()
    guide.dispose!()
    expect(scene.children).toHaveLength(0)
    expect(geoDispose).toHaveBeenCalledTimes(1)
    expect(texDispose).toHaveBeenCalledTimes(1)
    expect(matDispose).toHaveBeenCalledTimes(TOPICS.length)
  })
})

import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { TOPICS, type TopicId } from './about'
import { createGuide } from './guide'

function mockCanvas(withContext: boolean) {
  const ctx = withContext
    ? { font: '', textAlign: '', textBaseline: '', fillStyle: '', fillText: vi.fn() }
    : null
  const createElement = vi.fn(() => ({ width: 0, height: 0, getContext: vi.fn(() => ctx) }))
  vi.stubGlobal('document', { createElement })
  return { ctx, createElement }
}

const FONTS = { display: 'sans-serif', mono: 'monospace' }

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('createGuide', () => {
  it('survives a null 2D canvas context without throwing', () => {
    mockCanvas(false)
    const scene = new THREE.Scene()
    const open = vi.fn()
    const guide = createGuide({ scene, fonts: FONTS, open })
    expect(guide.spots()).toHaveLength(TOPICS.length)
    expect(scene.children).toHaveLength(TOPICS.length)
  })

  it('defensively copies, deduplicates, and filters topic IDs in load() and see()', () => {
    mockCanvas(true)
    const scene = new THREE.Scene()
    const guide = createGuide({ scene, fonts: FONTS, open: vi.fn() })

    const input: TopicId[] = ['me', 'me', 'not-a-topic' as TopicId]
    guide.load(input)
    // External mutation must not alter internal seen state.
    input.push('tiny')

    // Unknown IDs passed to see() must not be added.
    const afterInvalid = guide.see('bogus' as TopicId)
    expect(afterInvalid).toEqual(['me'])

    // Mutating the array returned by see() must not alter internal state.
    afterInvalid.push('x')
    expect(guide.see('tiny')).toEqual(['me', 'tiny'])

    // Unseen topics remain bright while seen topics are dimmed.
    const meIdx = TOPICS.findIndex((t) => t.id === 'me')
    const xIdx = TOPICS.findIndex((t) => t.id === 'x')
    const meMat = (scene.children[meIdx] as THREE.Mesh).material as THREE.MeshBasicMaterial
    const xMat = (scene.children[xIdx] as THREE.Mesh).material as THREE.MeshBasicMaterial
    expect(meMat.color.r).toBeLessThan(xMat.color.r)
  })

  it('ignores non-finite clock or face in tick() instead of poisoning transforms with NaN', () => {
    mockCanvas(true)
    const scene = new THREE.Scene()
    const guide = createGuide({ scene, fonts: FONTS, open: vi.fn() })

    guide.tick(1, 0.5)
    const before = scene.children.map((m) => ({ y: m.position.y, ry: m.rotation.y }))
    for (const b of before) {
      expect(Number.isFinite(b.y)).toBe(true)
      expect(Number.isFinite(b.ry)).toBe(true)
    }

    for (const [clock, face] of [[NaN, 0.5], [Infinity, 0.5], [-Infinity, 0.5], [2, NaN], [2, Infinity]] as const) {
      guide.tick(clock, face)
      scene.children.forEach((m, i) => {
        expect(m.position.y).toBe(before[i].y)
        expect(m.rotation.y).toBe(before[i].ry)
      })
    }
  })
})

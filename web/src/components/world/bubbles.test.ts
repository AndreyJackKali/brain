import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createBubbles } from './bubbles'

class FakeElement {
  className = ''
  textContent = ''
  dataset: Record<string, string> = {}
  style: Record<string, string> = {}
  children: FakeElement[] = []
  clientWidth = 1000
  clientHeight = 600
  removed = false

  append(...nodes: FakeElement[]) { this.children.push(...nodes) }
  remove() { this.removed = true }
}

function makeCamera() {
  const camera = new THREE.PerspectiveCamera(45, 1000 / 600, 0.5, 100)
  camera.position.set(0, 2, 10)
  camera.lookAt(0, 2, 0)
  camera.updateMatrixWorld()
  camera.updateProjectionMatrix()
  return camera
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('createBubbles', () => {
  it('returns false without crashing when created with zero slots', () => {
    vi.stubGlobal('document', { createElement: () => new FakeElement() })
    const box = new FakeElement()
    const bubbles = createBubbles(box as unknown as HTMLElement, makeCamera(), 0)
    const head = new THREE.Object3D()
    head.position.set(0, 0, 0)

    expect(() => bubbles.think(head, 'hello', 'teeny')).not.toThrow()
    expect(bubbles.think(head, 'hello', 'teeny')).toBe(false)
  })

  it('rejects objects behind the camera, non-finite coordinates, or zero-sized containers', () => {
    vi.stubGlobal('document', { createElement: () => new FakeElement() })
    const box = new FakeElement()
    const bubbles = createBubbles(box as unknown as HTMLElement, makeCamera(), 2)

    const behind = new THREE.Object3D()
    behind.position.set(0, 0, 20)
    expect(bubbles.think(behind, 'behind', 'worker')).toBe(false)

    // Closer than the near plane (camera at z=10, near=0.5, HEAD=2.3) projects to NDC z < -1.
    const tooClose = new THREE.Object3D()
    tooClose.position.set(0, -0.3, 9.8)
    expect(bubbles.think(tooClose, 'near', 'worker')).toBe(false)

    const bad = new THREE.Object3D()
    bad.position.set(NaN, 0, 0)
    expect(bubbles.think(bad, 'nan', 'worker')).toBe(false)

    box.clientWidth = 0
    const front = new THREE.Object3D()
    front.position.set(0, 0, 0)
    expect(bubbles.think(front, 'collapsed', 'worker')).toBe(false)
  })

  it('sets transform immediately on think and lets teeny evict a nearby slot', () => {
    vi.stubGlobal('document', { createElement: () => new FakeElement() })
    const box = new FakeElement()
    const camera = makeCamera()
    const bubbles = createBubbles(box as unknown as HTMLElement, camera, 1)
    const expectedTransform = (o: THREE.Object3D) => {
      const p = o.position.clone()
      p.y += 2.3
      p.project(camera)
      return `translate(${((p.x * 0.5 + 0.5) * box.clientWidth).toFixed(1)}px, ${((0.5 - p.y * 0.5) * box.clientHeight).toFixed(1)}px)`
    }

    const worker = new THREE.Object3D()
    worker.position.set(0, 0, 0)
    expect(bubbles.think(worker, 'hi', 'worker')).toBe(true)
    const workerTransform = expectedTransform(worker)
    expect(box.children[0].style.transform).toBe(workerTransform)

    const teeny = new THREE.Object3D()
    teeny.position.set(0.4, 0, 0)
    expect(bubbles.think(teeny, 'my turn', 'teeny')).toBe(true)
    const teenyTransform = expectedTransform(teeny)
    expect(teenyTransform).not.toBe(workerTransform)
    expect(box.children[0].dataset.who).toBe('teeny')
    expect(box.children[0].style.transform).toBe(teenyTransform)
  })

  it('ignores negative or NaN dt in tick instead of making bubbles immortal', () => {
    vi.stubGlobal('document', { createElement: () => new FakeElement() })
    const box = new FakeElement()
    const bubbles = createBubbles(box as unknown as HTMLElement, makeCamera(), 1)
    const head = new THREE.Object3D()
    head.position.set(0, 0, 0)
    expect(bubbles.think(head, 'hi', 'worker')).toBe(true)

    bubbles.tick(NaN, true)
    bubbles.tick(-10, true)
    bubbles.tick(5, true)
    expect(box.children[0].dataset.on).toBe('false')
  })
})

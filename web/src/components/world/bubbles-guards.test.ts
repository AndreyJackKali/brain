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

describe('createBubbles guards', () => {
  it('projects world positions for parented heads and falls back when userData.head is non-finite', () => {
    vi.stubGlobal('document', { createElement: () => new FakeElement() })
    const box = new FakeElement()
    const bubbles = createBubbles(box as unknown as HTMLElement, makeCamera(), 2)

    const originHead = new THREE.Object3D()
    originHead.userData.head = NaN
    expect(bubbles.think(originHead, 'origin', 'worker')).toBe(true)
    const originTransform = box.children[0].style.transform

    const parentGroup = new THREE.Group()
    parentGroup.position.set(3.5, 0, 0)
    const childHead = new THREE.Object3D()
    parentGroup.add(childHead)

    expect(bubbles.think(childHead, 'offset', 'teeny')).toBe(true)
    expect(box.children[1].style.transform).not.toBe(originTransform)
  })

  it('rejects empty or whitespace-only thoughts, caps bubble lifetime on long text, and disables slots after dispose', () => {
    vi.stubGlobal('document', { createElement: () => new FakeElement() })
    const box = new FakeElement()
    const bubbles = createBubbles(box as unknown as HTMLElement, makeCamera(), 1)
    const head = new THREE.Object3D()

    expect(bubbles.think(head, '', 'worker')).toBe(false)
    expect(bubbles.think(head, '   \n\t  ', 'teeny')).toBe(false)
    expect(box.children[0].dataset.on).toBe('false')

    expect(bubbles.think(head, 'a'.repeat(1000), 'worker')).toBe(true)
    bubbles.tick(15, true)
    expect(box.children[0].dataset.on).toBe('false')

    bubbles.dispose()
    expect(bubbles.think(head, 'after dispose', 'teeny')).toBe(false)
  })
})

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

describe('createBubbles head/control guards, camera matrix refresh, and worker eviction preference', () => {
  it('guards nullish heads and invalid speaker roles and strips ASCII/C1 control characters', () => {
    vi.stubGlobal('document', { createElement: () => new FakeElement() })
    const box = new FakeElement()
    const bubbles = createBubbles(box as unknown as HTMLElement, makeCamera(), 2)
    const head = new THREE.Object3D()

    expect(bubbles.think(null as unknown as THREE.Object3D, 'hello', 'worker')).toBe(false)
    expect(bubbles.think(head, 'hello', 'bogus' as 'worker')).toBe(false)
    expect(bubbles.think(head, '\u0000\u0007\u0085\n', 'worker')).toBe(false)

    expect(bubbles.think(head, 'hi\u0000there\nfriend', 'worker')).toBe(true)
    expect(box.children[0].children[0].textContent).toBe('hi there friend')
  })

  it('refreshes camera world matrix on placement and prefers evicting worker slots over teeny slots', () => {
    vi.stubGlobal('document', { createElement: () => new FakeElement() })
    const box = new FakeElement()
    const camera = makeCamera()
    const bubbles = createBubbles(box as unknown as HTMLElement, camera, 2)

    const teenyA = new THREE.Object3D()
    teenyA.position.set(-3.5, 0, 0)
    const worker = new THREE.Object3D()
    worker.position.set(3.5, 0, 0)
    const teenyB = new THREE.Object3D()
    teenyB.position.set(1.5, 0, 0)

    // Short teeny thought (smaller `left`) vs long worker thought (larger `left`).
    expect(bubbles.think(teenyA, 'gm', 'teeny')).toBe(true)
    expect(bubbles.think(worker, 'carrying a very long thought across the terrace today', 'worker')).toBe(true)

    // Move camera without manually calling camera.updateMatrixWorld()
    camera.position.set(0.4, 2, 10)

    expect(bubbles.think(teenyB, 'hold on', 'teeny')).toBe(true)
    // Both slots should now belong to teeny (worker evicted rather than shorter teenyA).
    expect(box.children.map((c) => c.dataset.who)).toEqual(['teeny', 'teeny'])

    const expected = teenyB.position.clone()
    expected.y += 2.3
    camera.updateMatrixWorld()
    expected.project(camera)
    const expectedTransform = `translate(${((expected.x * 0.5 + 0.5) * box.clientWidth).toFixed(1)}px, ${((0.5 - expected.y * 0.5) * box.clientHeight).toFixed(1)}px)`
    expect(box.children[1].style.transform).toBe(expectedTransform)
  })
})

import * as THREE from 'three'

/** Thought bubbles: a few page elements that follow heads around, so the words stay sharp. */

interface Slot { element: HTMLElement; text: HTMLElement; head: THREE.Object3D | null; left: number; x: number; y: number }

const HEAD = 2.3
const v = new THREE.Vector3()

export function createBubbles(box: HTMLElement, camera: THREE.PerspectiveCamera, count: number) {
  const slots: Slot[] = Array.from({ length: count }, () => {
    const element = document.createElement('div')
    element.className = 'world-thought'
    const text = document.createElement('span')
    element.append(text, document.createElement('i'), document.createElement('i'))
    element.dataset.on = 'false'
    box.append(element)
    return { element, text, head: null, left: 0, x: 0, y: 0 }
  })

  const place = (o: THREE.Object3D, w: number, h: number) => {
    v.copy(o.position)
    v.y += (o.userData.head as number | undefined) ?? HEAD
    v.project(camera)
    if (v.z > 1 || Math.abs(v.x) > 0.9 || v.y > 0.8 || v.y < -0.7) return null
    return { x: (v.x * 0.5 + 0.5) * w, y: (0.5 - v.y * 0.5) * h }
  }
  const drop = (s: Slot) => {
    s.head = null
    s.element.dataset.on = 'false'
  }

  return {
    /** Gives a head a thought, unless it has one, is off screen, or would talk over someone. */
    think(head: THREE.Object3D, text: string, who: 'worker' | 'teeny'): boolean {
      // Teeny gets a word in even when everyone is thinking.
      const slot = slots.find((s) => !s.head) ?? (who === 'teeny' ? slots.reduce((a, b) => (a.left < b.left ? a : b)) : undefined)
      if (!slot || slots.some((s) => s.head === head)) return false
      const at = place(head, box.clientWidth, box.clientHeight)
      if (!at || slots.some((s) => s.head && Math.abs(s.x - at.x) < 190 && Math.abs(s.y - at.y) < 74)) return false
      Object.assign(slot, { head, left: 2.6 + text.length * 0.07, ...at })
      slot.text.textContent = text
      slot.element.dataset.who = who
      slot.element.dataset.on = 'true'
      return true
    },
    tick(dt: number, show: boolean) {
      const w = box.clientWidth
      const h = box.clientHeight
      for (const s of slots) {
        if (!s.head) continue
        s.left -= dt
        const at = place(s.head, w, h)
        const crowded = at && slots.some((o) => o !== s && o.head && o.left > s.left && Math.abs(o.x - at.x) < 150 && Math.abs(o.y - at.y) < 54)
        if (!show || s.left <= 0 || !at || crowded) { drop(s); continue }
        s.x = at.x
        s.y = at.y
        s.element.style.transform = `translate(${at.x.toFixed(1)}px, ${at.y.toFixed(1)}px)`
      }
    },
    dispose() { slots.forEach((s) => s.element.remove()) },
  }
}

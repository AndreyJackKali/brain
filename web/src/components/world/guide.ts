import * as THREE from 'three'
import { TOPICS, type TopicId } from './about'
import type { Spot } from './fun'
import { byId } from './layout'
import { seeded, type Fonts } from './textures'

/** The question marks over the stands. Bright until you've read them. */
export function createGuide({ scene, fonts, open }: { scene: THREE.Scene; fonts: Fonts; open(id: TopicId): void }) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 192
  const g = canvas.getContext('2d')
  if (g) {
    g.font = `700 178px ${fonts.display}`
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    g.fillStyle = '#fff'
    g.fillText('?', 96, 104)
  }
  const map = new THREE.CanvasTexture(canvas)
  map.colorSpace = THREE.SRGBColorSpace
  const shape = new THREE.PlaneGeometry(1.05, 1.05)
  const random = seeded(12)
  const marks = TOPICS.map((t) => {
    const p = byId[t.on]
    const y = p.y + 1.95
    const material = new THREE.MeshBasicMaterial({ map, transparent: true, alphaTest: 0.25, side: THREE.DoubleSide })
    const mark = new THREE.Mesh(shape, material)
    mark.position.set(p.x + t.x, y, p.z + t.z)
    scene.add(mark)
    return { t, mark, material, y, at: random() * 6 }
  })
  const valid = new Set<TopicId>(TOPICS.map((t) => t.id))
  let seen: TopicId[] = []
  let disposed = false
  const paint = () => marks.forEach((m) => m.material.color.set('#ffd23d').multiplyScalar(seen.includes(m.t.id) ? 0.4 : 1.9))
  paint()
  return {
    see(id: TopicId) {
      if (disposed) return [...seen]
      if (valid.has(id) && !seen.includes(id)) seen = [...seen, id]
      paint()
      return [...seen]
    },
    load(ids: TopicId[]) {
      if (disposed) return
      const list = Array.isArray(ids) ? ids : []
      seen = [...new Set(list.filter((id) => valid.has(id)))]
      paint()
    },
    spots: (): Spot[] => (disposed ? [] : marks.map(({ t, mark }) => ({
      x: mark.position.x,
      z: mark.position.z,
      reach: 1.9,
      prompt: `read about ${t.name}`,
      act: () => {
        if (!disposed) open(t.id)
      },
    }))),
    tick(clock: number, face: number) {
      if (disposed || !Number.isFinite(clock) || !Number.isFinite(face)) return
      marks.forEach((m) => {
        m.mark.position.y = m.y + Math.sin(clock * 1.5 + m.at) * 0.07
        // It keeps its face to you, more or less.
        m.mark.rotation.y = face + Math.sin(clock * 0.9 + m.at) * 0.35
      })
    },
    dispose() {
      if (disposed) return
      disposed = true
      marks.forEach(({ mark, material }) => {
        mark.removeFromParent()
        material.dispose()
      })
      shape.dispose()
      map.dispose()
    },
  }
}

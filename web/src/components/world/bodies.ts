import * as THREE from 'three'
import type { HatId } from './activities'
import { Batch } from './kit'
import type { Materials } from './materials'

/** Bodies: mine, from the character sheet, in a hoodie; and the mascots', yours included, who are the same egg in a uniform. */

type V3 = [number, number, number]

const smin = (a: number, b: number, k: number) => {
  if (!Number.isFinite(k) || k <= 0) return Math.min(a, b)
  const h = Math.max(k - Math.abs(a - b), 0) / k
  return Math.min(a, b) - h * h * k * 0.25
}

/** My body as a distance: a wide seat, a narrow top and two stub feet, melted together. */
function body(x: number, y: number, z: number) {
  const ball = (cx: number, cy: number, r: number, sx = 1, sy = 1, sz = 1) =>
    (Math.hypot((x - cx) / sx, (y - cy) / sy, z / sz) - r) * Math.min(sx, sy, sz)
  let d = ball(0, 0.62, 0.56, 1.08, 0.95, 0.92)
  d = smin(d, ball(0, 1.04, 0.4), 0.42)
  d = smin(d, ball(-0.31, 0.3, 0.31, 1, 0.98, 1.08), 0.14)
  return smin(d, ball(0.31, 0.3, 0.31, 1, 0.98, 1.08), 0.14)
}

/** Shrink-wraps a sphere on to a distance function. */
function wrap(sdf: typeof body, centre: V3, w = 72, h = 56) {
  const g = new THREE.SphereGeometry(1, w, h)
  const p = g.getAttribute('position')
  const n = g.getAttribute('normal')
  for (let i = 0; i < p.count; i++) {
    const [dx, dy, dz] = [p.getX(i), p.getY(i), p.getZ(i)]
    let lo = 0
    let hi = 2
    for (let k = 0; k < 24; k++) {
      const mid = (lo + hi) / 2
      if (sdf(centre[0] + dx * mid, centre[1] + dy * mid, centre[2] + dz * mid) < 0) lo = mid
      else hi = mid
    }
    const [x, y, z] = [centre[0] + dx * lo, centre[1] + dy * lo, centre[2] + dz * lo]
    const e = 0.004
    const normal = new THREE.Vector3(
      sdf(x + e, y, z) - sdf(x - e, y, z), sdf(x, y + e, z) - sdf(x, y - e, z), sdf(x, y, z + e) - sdf(x, y, z - e),
    ).normalize()
    p.setXYZ(i, x, y, z)
    n.setXYZ(i, normal.x, normal.y, normal.z)
  }
  return g
}

/** The point on the front of a body at x, y, and the turn that lays something flat on it. */
function onFace(sdf: typeof body, x: number, y: number) {
  let z = 1.4
  while (z > 0 && sdf(x, y, z) > 0) z -= 0.002
  const e = 0.01
  const n = new THREE.Vector3(sdf(x + e, y, z) - sdf(x - e, y, z), sdf(x, y + e, z) - sdf(x, y - e, z), sdf(x, y, z + e) - sdf(x, y, z - e)).normalize()
  return { at: new THREE.Vector3(x, y, z), turn: new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), n) }
}

const YELLOW = '#ffc800'
const INK = '#0c0a0a'
const BLUSH = '#ff7f6e'

const flat = (r: number, sx: number, sy: number, sz: number) => new THREE.SphereGeometry(r, 20, 14).scale(sx, sy, sz)

/** The blob over every head. It isn't attached: it hangs there, wobbles, and trails behind when its owner moves. */
function floatBlob(blob: THREE.Object3D, height: number, time: number, speed: number, air = 0) {
  const w = Math.sin(time * 3.1) * 0.07
  const v = Math.sin(time * 2.3 + 1) * 0.06
  blob.position.set(Math.sin(time * 1.3) * 0.025, height + Math.sin(time * 1.9) * 0.045 - air * 0.1 + Math.sin(time * 21) * 0.018 * speed, -0.13 * speed)
  blob.scale.set(1 + w - air * 0.08, 1 - w + v + air * 0.18, 1 - v + speed * 0.09)
}

/** The half-moon smile, with a tongue in it. */
function mouth(b: Batch, material: 'gloss', size = 1) {
  const half = new THREE.SphereGeometry(0.1 * size, 20, 12, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2).scale(1, 1, 0.24)
  const lid = new THREE.CircleGeometry(0.1 * size, 20).rotateX(-Math.PI / 2).scale(1, 1, 0.24)
  b.add(material, half, '#2a0d0c').add(material, lid, '#2a0d0c')
  b.add(material, flat(0.052 * size, 1.1, 0.62, 0.3), '#ff6b62', 0, -0.055 * size, 0.014)
}

export interface Teeny {
  root: THREE.Group
  /** Everything that leans and bounces. A bow goes on this. */
  trunk: THREE.Group
  /** speed 0 to 1 is standing to running. */
  pose(time: number, speed: number, air: number, mood: 'happy' | 'cross' | 'shock'): void
  /** Releases per-instance geometries, chest print texture, and materials. */
  dispose?(): void
}

const paint = (geometry: THREE.BufferGeometry, color: string) => {
  const b = new Batch().add('skin', geometry, color)
  const merged = b.geometry('skin')
  b.dispose()
  return merged
}

/** Shrink-wrapped once and shared with the spares. */
let teenyShape: THREE.BufferGeometry | undefined

/** What a hoodie is made of, and the word on it. */
export interface Hoodie { font: string; word: string; cloth: string; trim: string; ink: string }

/** Mine. There are four more the same at home. */
export const blackHoodie = (font: string): Hoodie => ({ font, word: 'EXIT', cloth: '#17181d', trim: '#2c2e37', ink: '#ffffff' })

/** How far out from the middle something lies on the body, at a height and an angle from the front. */
function reach(y: number, angle: number, gap: number) {
  let lo = 0
  let hi = 1.2
  for (let i = 0; i < 20; i++) {
    const mid = (lo + hi) / 2
    if (body(Math.sin(angle) * mid, y, Math.cos(angle) * mid) < gap) lo = mid
    else hi = mid
  }
  return new THREE.Vector3(Math.sin(angle) * lo, y, Math.cos(angle) * lo)
}

/** Cloth laid over the body between two heights, across a range of angles. */
function drape(low: (a: number) => number, high: (a: number) => number, from: number, to: number, gap: number, w = 64, h = 14) {
  const g = new THREE.PlaneGeometry(1, 1, w, h)
  const p = g.getAttribute('position')
  for (let i = 0; i < p.count; i++) {
    const a = from + (p.getX(i) + 0.5) * (to - from)
    const at = reach(low(a) + (p.getY(i) + 0.5) * (high(a) - low(a)), a, gap)
    p.setXYZ(i, at.x, at.y, at.z)
  }
  g.computeVertexNormals()
  return g
}

/** A hoodie, hood down. Cut to leave the face alone and show some seat. */
function hoodie(b: Batch, { cloth: HOODIE, trim: HOODIE_DARK }: Hoodie) {
  const hem = () => 0.36
  // Low under the chin, up at the back of the neck.
  const neck = (a: number) => 0.87 - Math.cos(a) * 0.07
  const cord = (height: (a: number) => number, from: number, to: number, gap: number, thick: number, closed: boolean) =>
    new THREE.TubeGeometry(new THREE.CatmullRomCurve3(Array.from({ length: 33 - (closed ? 1 : 0) }, (_, i) => reach(height(from + (i / 32) * (to - from)), from + (i / 32) * (to - from), gap)), closed), 96, thick, 8, closed)
  b.add('cloth', drape(hem, neck, -Math.PI, Math.PI, 0.035), HOODIE)
  b.add('cloth', cord(hem, 0, Math.PI * 2, 0.03, 0.045, true), HOODIE_DARK)
  b.add('cloth', cord(neck, 0, Math.PI * 2, 0.015, 0.042, true), HOODIE)
  // The hood, down: a roll that is fat behind the neck and gone by the cheeks, over a slumped bag.
  const [from, to] = [Math.PI * 0.3, Math.PI * 1.7]
  const spine = new THREE.CatmullRomCurve3(Array.from({ length: 25 }, (_, i) => reach(neck(from + (i / 24) * (to - from)) + 0.02, from + (i / 24) * (to - from), 0.02)))
  const [along, round] = [48, 12]
  const roll = new THREE.TubeGeometry(spine, along, 1, round, false)
  const p = roll.getAttribute('position')
  for (let i = 0; i <= along; i++) {
    const c = spine.getPointAt(i / along)
    const fat = 0.02 + 0.1 * Math.sin((i / along) * Math.PI) ** 0.8
    for (let j = 0; j <= round; j++) {
      const k = i * (round + 1) + j
      p.setXYZ(k, c.x + (p.getX(k) - c.x) * fat, c.y + (p.getY(k) - c.y) * fat, c.z + (p.getZ(k) - c.z) * fat)
    }
  }
  roll.computeVertexNormals()
  b.add('cloth', roll, HOODIE)
  b.add('cloth', new THREE.SphereGeometry(0.27, 24, 16).scale(1.05, 0.85, 0.5), HOODIE, 0, 0.8, -0.5, 0.25)
  // The front pocket, and the strings, which stop short of the word.
  b.add('cloth', drape(() => 0.41, () => 0.545, -0.52, 0.52, 0.062, 24, 6), HOODIE_DARK)
  b.add('cloth', drape(() => 0.535, () => 0.55, -0.5, 0.5, 0.07, 24, 1), HOODIE)
  for (const s of [-1, 1]) {
    const points = [0, 1, 2].map((i) => reach(0.81 - i * 0.032, s * (0.17 + i * 0.015), 0.065))
    b.add('cloth', new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points), 10, 0.014, 6), '#f4efe2')
    b.add('gloss', new THREE.CapsuleGeometry(0.018, 0.022, 4, 8), '#f4efe2', points[2].x, points[2].y - 0.012, points[2].z)
  }
}

/** The word on my chest. */
function print({ font, word, ink }: Hoodie) {
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 96
  const g = canvas.getContext('2d')
  if (g) {
    g.font = `700 88px ${font}`
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    g.fillStyle = ink
    g.fillText(word, 128, 52, 250)
  }
  const map = new THREE.CanvasTexture(canvas)
  map.colorSpace = THREE.SRGBColorSpace
  map.anisotropy = 8
  return new THREE.Mesh(drape(() => 0.58, () => 0.7, -0.31, 0.31, 0.045, 20, 4), new THREE.MeshStandardMaterial({ map, transparent: true, roughness: 0.8, polygonOffset: true, polygonOffsetFactor: -2 }))
}

/** Without a hoodie, it's a spare. */
export function buildTeeny(materials: Materials, tint = YELLOW, wears?: Hoodie): Teeny & { dispose(): void } {
  const root = new THREE.Group()
  const trunk = new THREE.Group()
  root.add(trunk)
  const put = (parent: THREE.Object3D, geometry: THREE.BufferGeometry, material: THREE.Material) => {
    const mesh = new THREE.Mesh(geometry, material)
    mesh.castShadow = mesh.receiveShadow = true
    parent.add(mesh)
    return mesh
  }
  teenyShape ??= wrap(body, [0, 0.66, 0])
  put(trunk, paint(teenyShape, tint), materials.skin)
  const ball = put(trunk, paint(new THREE.SphereGeometry(0.25, 36, 26), tint), materials.skin)
  if (wears) {
    const top = new Batch()
    hoodie(top, wears)
    trunk.add(top.build(materials), print(wears))
  }

  const place = (object: THREE.Object3D, x: number, y: number, lift = 0) => {
    const { at, turn } = onFace(body, x, y)
    object.position.copy(at).add(new THREE.Vector3(0, 0, lift).applyQuaternion(turn))
    object.quaternion.copy(turn)
    trunk.add(object)
    return object
  }
  const eyes = [-1, 1].map((s) => {
    const eye = new Batch()
      .add('gloss', flat(0.1, 0.78, 1, 0.34), INK)
      .add('gloss', flat(0.034, 1, 1.15, 0.4), '#ffffff', 0.018, 0.045, 0.028, 0, 0, 0, 1.4)
      .add('gloss', flat(0.014, 1, 1, 0.4), '#ffffff', -0.024, -0.04, 0.028)
      .build(materials)
    place(eye, s * 0.19, 1.06)
    const cheek = new Batch().add('cloth', flat(0.082, 1.15, 0.76, 0.1), BLUSH).build(materials)
    place(cheek, s * 0.31, 0.94)
    return eye
  })
  const smileBatch = new Batch()
  mouth(smileBatch, 'gloss')
  const smile = smileBatch.build(materials)
  place(smile, 0, 0.975, 0.004)
  const gasp = new Batch().add('gloss', flat(0.05, 0.85, 1.1, 0.3), '#2a0d0c').build(materials)
  place(gasp, 0, 0.94)
  const brows = [-1, 1].map((s) => {
    const brow = new Batch().add('gloss', new THREE.CapsuleGeometry(0.014, 0.1, 4, 8), INK, 0, 0, 0, 0, 0, Math.PI / 2 + s * 0.42).build(materials)
    place(brow, s * 0.18, 1.2, 0.006)
    return brow
  })

  const arms = [-1, 1].map((s) => {
    const shoulder = new THREE.Group()
    shoulder.position.set(s * (wears ? 0.54 : 0.47), wears ? 0.8 : 0.86, wears ? 0.05 : 0)
    const arm = new THREE.CapsuleGeometry(0.125, 0.3, 10, 20)
    const p = arm.getAttribute('position')
    // Heavier at the hand.
    for (let i = 0; i < p.count; i++) {
      const k = 1 - p.getY(i) * 0.75
      p.setX(i, p.getX(i) * k)
      p.setZ(i, p.getZ(i) * k)
    }
    arm.computeVertexNormals()
    arm.translate(0, -0.2, 0)
    put(shoulder, paint(arm, tint), materials.skin)
    if (wears) {
      // A sleeve over all but the hand, with a cuff.
      const sleeve = arm.clone().scale(1.24, 0.8, 1.24)
      shoulder.add(new Batch()
        .add('cloth', sleeve, wears.cloth, 0, 0.02, 0)
        .add('cloth', new THREE.TorusGeometry(0.155, 0.042, 8, 22), wears.trim, 0, -0.31, 0, Math.PI / 2)
        .build(materials))
    }
    trunk.add(shoulder)
    return shoulder
  })

  let disposed = false
  return {
    root, trunk,
    pose(time, speed, air, mood) {
      if (!Number.isFinite(time) || !Number.isFinite(speed) || !Number.isFinite(air)) return
      const step = time * 11
      const go = Math.max(0, Math.min(1, speed))
      const lift = Math.max(0, air)
      const breathe = Math.sin(time * 2.2) * 0.012
      const squash = Math.abs(Math.sin(step)) * 0.08 * go
      trunk.position.y = Math.abs(Math.sin(step)) * 0.13 * go
      trunk.rotation.z = Math.sin(step) * 0.13 * go
      trunk.rotation.y = Math.sin(step) * 0.16 * go
      trunk.rotation.x = 0.12 * go
      const stretch = lift * 0.12
      trunk.scale.set(1 - squash * 0.4 - stretch * 0.5 - breathe, 1 + squash + stretch + breathe, 1 - squash * 0.4 - stretch * 0.5 - breathe)
      floatBlob(ball, 1.86, time, go, lift)
      arms.forEach((arm, i) => {
        const s = i ? 1 : -1
        arm.rotation.z = s * ((wears ? 0.5 : 0.3) + lift * 1.3 + go * 0.28)
        arm.rotation.x = Math.sin(step) * 0.9 * go * s
      })
      const blink = (((time % 3.7) + 3.7) % 3.7) > 3.58 ? 0.08 : 1
      eyes.forEach((eye) => eye.scale.set(1, (mood === 'shock' ? 1.18 : 1) * blink, 1))
      smile.visible = mood !== 'shock'
      smile.scale.setScalar(mood === 'cross' ? 0.7 : 1)
      gasp.visible = mood === 'shock'
      brows.forEach((b) => { b.visible = mood === 'cross' })
    },
    dispose() {
      if (disposed) return
      disposed = true
      const sharedSet = new Set<THREE.Material>(Object.values(materials))
      const geos = new Set<THREE.BufferGeometry>()
      const mats = new Set<THREE.Material>()
      root.removeFromParent()
      root.traverse((o) => {
        if (o instanceof THREE.Mesh) {
          if (o.geometry !== teenyShape) geos.add(o.geometry)
          const list = Array.isArray(o.material) ? o.material : [o.material]
          for (const mat of list) {
            if (mat && !sharedSet.has(mat)) {
              const map = (mat as THREE.MeshStandardMaterial).map
              if (map) map.dispose()
              mats.add(mat)
            }
          }
        }
      })
      for (const geo of geos) geo.dispose()
      for (const mat of mats) mat.dispose()
    },
  }
}

/** Everyone's colours: skin, then uniform. */
const LIVERIES = {
  blue: ['#1f6dff', '#173a86'], amber: ['#ffab1f', '#33323a'], green: ['#67c42e', '#2f5f22'], purple: ['#8f3fe0', '#3d1f63'],
  pink: ['#ff6fae', '#7a2450'], teal: ['#19c8b4', '#0f4d57'], red: ['#f0402f', '#4a1a1f'], white: ['#f0ece2', '#4b5a7a'],
  orange: ['#ff7424', '#6b2f14'], sky: ['#74cdff', '#2a4d8f'], lime: ['#c6e82e', '#4a5a1a'], lilac: ['#c9a4ff', '#54407f'],
  warden: ['#c9cdd6', '#101116'],
} as const

export type Livery = keyof typeof LIVERIES

export type Carry = 'crate' | 'tablet' | null

/** The shapes the workers share. White here means "whatever colour the worker is". */
function workerParts() {
  const w = '#ffffff'
  const skin = new Batch()
    .add('skin', new THREE.SphereGeometry(0.46, 32, 24).scale(1, 1.04, 0.95), w, 0, 1.08, 0)
  const blob = new Batch().add('skin', new THREE.SphereGeometry(0.175, 20, 14), w)
  const suit = new Batch()
    .add('cloth', new THREE.SphereGeometry(0.46, 26, 18).scale(1, 0.82, 0.92), w, 0, 0.6, 0)
    .add('cloth', new THREE.TorusGeometry(0.4, 0.095, 10, 28), w, 0, 0.84, 0, Math.PI / 2, 0, 0, 1.35)
    .add('cloth', new THREE.TorusGeometry(0.455, 0.045, 8, 28), '#3a2a1c', 0, 0.52, 0, Math.PI / 2)
    .add('cloth', new THREE.BoxGeometry(0.13, 0.1, 0.05), '#ffcf5a', 0, 0.52, 0.44)
    .add('cloth', new THREE.BoxGeometry(0.03, 0.26, 0.03), w, 0, 0.68, 0.425, -0.12, 0, 0, 0.5)
  suit.box('cloth', w, 0.17, 0.14, 0.06, -0.22, 0.68, 0.38, -0.5).box('cloth', w, 0.17, 0.14, 0.06, 0.22, 0.68, 0.38, 0.5)
  suit.box('cloth', w, 0.56, 0.52, 0.26, 0, 0.72, -0.46).box('cloth', w, 0.4, 0.2, 0.12, 0, 0.62, -0.62)

  const face = new Batch()
  for (const s of [-1, 1]) {
    face.add('gloss', flat(0.09, 0.72, 1, 0.4), INK, s * 0.16, 1.12, 0.42, 0, s * 0.36)
    face.add('gloss', flat(0.03, 1, 1.1, 0.5), '#ffffff', s * 0.16 + 0.012, 1.16, 0.452, 0, s * 0.36, 0, 1.4)
    face.add('gloss', flat(0.07, 1.1, 0.72, 0.2), BLUSH, s * 0.27, 1, 0.352, 0, s * 0.65)
  }
  face.add('gloss', new THREE.TorusGeometry(0.055, 0.014, 6, 14, Math.PI), INK, 0, 1.035, 0.445, 0, 0, Math.PI)

  const shades = new Batch()
  for (const s of [-1, 1]) {
    shades.box('gloss', '#050608', 0.26, 0.17, 0.05, s * 0.155, 1.13, 0.43, s * 0.32)
    shades.box('gloss', '#050608', 0.04, 0.04, 0.42, s * 0.4, 1.16, 0.18, s * 0.28)
  }
  shades.box('gloss', '#050608', 0.12, 0.035, 0.05, 0, 1.17, 0.455)
  shades.box('gloss', '#20222a', 0.12, 0.02, 0.02, 0, 0.98, 0.43)
  shades.box('gloss', '#8c0f1e', 0.09, 0.3, 0.04, 0, 0.66, 0.43, 0, -0.12)

  const arm = new Batch()
    .add('cloth', new THREE.CapsuleGeometry(0.095, 0.22, 6, 12), w, 0, -0.14, 0)
    .add('cloth', new THREE.TorusGeometry(0.095, 0.03, 6, 14), w, 0, -0.27, 0, Math.PI / 2, 0, 0, 0.6)
  const hand = new Batch().add('skin', new THREE.SphereGeometry(0.115, 16, 12), w, 0, -0.36, 0)
  const leg = new Batch()
    .add('cloth', new THREE.CapsuleGeometry(0.12, 0.14, 6, 12), w, 0, -0.12, 0)
    .add('cloth', new THREE.SphereGeometry(0.16, 16, 10).scale(1, 0.62, 1.3), w, 0, -0.26, 0.05, 0, 0, 0, 0.55)

  const crate = new Batch()
  crate.box('wood', '#c08f52', 0.6, 0.46, 0.5)
  for (const x of [-0.27, 0.27]) for (const z of [-0.22, 0.22]) crate.box('wood', DARK, 0.09, 0.5, 0.09, x, 0, z)
  for (const y of [-0.21, 0.21]) for (const z of [-0.22, 0.22]) crate.box('wood', DARK, 0.62, 0.08, 0.08, 0, y, z)
  crate.box('wood', '#e8dcc0', 0.2, 0.14, 0.02, 0, 0, 0.26)
  const tablet = new Batch().box('metal', '#2b2f3a', 0.4, 0.03, 0.3)

  return {
    skin: skin.geometry('skin'), blob: blob.geometry('skin'), suit: suit.geometry('cloth'), face: face.geometry('gloss'), shades: shades.geometry('gloss'),
    arm: arm.geometry('cloth'), hand: hand.geometry('skin'), leg: leg.geometry('cloth'),
    crate: crate.geometry('wood'), tablet: tablet.geometry('metal'),
  }
}

const DARK = '#6b4527'

/** What a body is doing besides walking. */
export interface Doing { dance?: number; air?: number; sitting?: boolean }

export interface Worker {
  root: THREE.Object3D
  /** The part above the legs. A hat goes on this. */
  trunk: THREE.Object3D
  livery: Livery
  /** Change it between frames to pick up or put down. */
  carry: Carry
  /** How high the blob floats: more, over a hat. */
  blobAt: number
  /** `dance` lifts the arms and hops on the beat, 0 to 1. */
  pose(time: number, speed: number, look: number, doing?: Doing): void
}

const SKIN_PARTS = new Set(['skin', 'blob', 'hand'])
const SUIT_PARTS = new Set(['suit', 'arm', 'leg'])

/** Everyone in uniform, drawn in ten calls however many there are. */
export class Crowd {
  readonly group = new THREE.Group()
  readonly workers: Worker[] = []
  private drawn: { part: string; mesh: THREE.InstancedMesh; nodes: THREE.Object3D[] }[] = []

  /** Skin and uniform for everyone here. */
  dye(skin: string, suit: string) {
    for (const { mesh, part } of this.drawn) {
      const color = SKIN_PARTS.has(part) ? skin : SUIT_PARTS.has(part) ? suit : null
      if (!color || !mesh.instanceColor) continue
      for (let i = 0; i < mesh.count; i++) mesh.setColorAt(i, new THREE.Color(color))
      mesh.instanceColor.needsUpdate = true
    }
  }

  constructor(roster: { livery: Livery; carry: Carry }[], materials: Materials) {
    const nodes: Record<keyof ReturnType<typeof workerParts>, { node: THREE.Object3D; color: string }[]> = {
      skin: [], blob: [], suit: [], face: [], shades: [], arm: [], hand: [], leg: [], crate: [], tablet: [],
    }
    for (const { livery, carry } of roster) {
      const root = new THREE.Object3D()
      const trunk = new THREE.Object3D()
      root.add(trunk)
      nodes.skin.push({ node: trunk, color: LIVERIES[livery][0] })
      const blob = new THREE.Object3D()
      trunk.add(blob)
      nodes.blob.push({ node: blob, color: LIVERIES[livery][0] })
      nodes.suit.push({ node: trunk, color: LIVERIES[livery][1] })
      nodes[livery === 'warden' ? 'shades' : 'face'].push({ node: trunk, color: '#fff' })
      const limb = (part: 'arm' | 'leg', x: number, y: number, parent: THREE.Object3D) => {
        const node = new THREE.Object3D()
        node.position.set(x, y, 0)
        parent.add(node)
        nodes[part].push({ node, color: LIVERIES[livery][1] })
        if (part === 'arm') nodes.hand.push({ node, color: LIVERIES[livery][0] })
        return node
      }
      const arms = [-1, 1].map((s) => limb('arm', s * 0.44, 0.78, trunk))
      const legs = [-1, 1].map((s) => limb('leg', s * 0.19, 0.36, root))
      const held = new THREE.Object3D()
      held.position.set(0, 0.56, 0.68)
      trunk.add(held)
      if (carry) nodes[carry].push({ node: held, color: '#fff' })
      if (carry === 'tablet') { held.position.set(0, 0.66, 0.56); held.rotation.x = 0.7 }
      const worker: Worker = {
        root, trunk, livery, carry, blobAt: 1.84,
        pose(time, speed, look, { dance = 0, air = 0, sitting = false } = {}) {
          if (!Number.isFinite(time) || !Number.isFinite(speed) || !Number.isFinite(look) || !Number.isFinite(dance) || !Number.isFinite(air)) return
          const step = time * 9
          const go = Math.max(0, Math.min(1, speed))
          const hop = Math.max(0, air)
          const groove = Math.max(0, Math.min(1, dance))
          trunk.position.y = (sitting ? -0.2 : 0) + Math.abs(Math.sin(step)) * 0.06 * go + Math.sin(time * 2) * 0.008 + Math.abs(Math.sin(time * 5)) * 0.16 * groove
          trunk.rotation.set(sitting ? -0.14 : 0.06 * go, look, Math.sin(step) * 0.07 * go + Math.sin(time * 5) * 0.14 * groove)
          legs.forEach((l, i) => { l.rotation.x = sitting ? -1.4 : Math.sin(step + i * Math.PI) * 0.75 * go + hop * (i ? 0.5 : -0.5) })
          arms.forEach((a, i) => {
            const s = i ? 1 : -1
            if (worker.carry) {
              a.rotation.set(-1.15 + (worker.carry === 'tablet' ? Math.sin(time * 6 + i * 2) * 0.07 : 0), 0, s * -0.18)
            } else a.rotation.set(Math.sin(step + i * Math.PI + Math.PI) * 0.7 * go, 0, s * (0.22 + hop * 1.6 + groove * (1.9 + Math.sin(time * 10 + i) * 0.35)))
          })
          held.scale.setScalar(worker.carry ? 1 : 0)
          floatBlob(blob, worker.blobAt, time, go, hop)
        },
      }
      this.workers.push(worker)
    }
    const parts = workerParts()
    const material = { skin: materials.skin, blob: materials.skin, suit: materials.cloth, face: materials.gloss, shades: materials.gloss, arm: materials.cloth, hand: materials.skin, leg: materials.cloth, crate: materials.wood, tablet: materials.metal }
    for (const key of Object.keys(parts) as (keyof typeof parts)[]) {
      const list = nodes[key]
      if (!list.length) {
        parts[key].dispose()
        continue
      }
      const mesh = new THREE.InstancedMesh(parts[key], material[key], list.length)
      list.forEach(({ color }, i) => mesh.setColorAt(i, new THREE.Color(color)))
      mesh.castShadow = mesh.receiveShadow = true
      mesh.frustumCulled = false
      this.group.add(mesh)
      this.drawn.push({ part: key, mesh, nodes: list.map((l) => l.node) })
    }
  }

  /** Copies every worker's joints to the GPU. Call after posing them. */
  sync() {
    for (const w of this.workers) w.root.updateMatrixWorld(true)
    for (const { mesh, nodes } of this.drawn) {
      nodes.forEach((node, i) => mesh.setMatrixAt(i, node.matrixWorld))
      mesh.instanceMatrix.needsUpdate = true
    }
  }

  /** Detaches instanced meshes and releases their merged part geometries idempotently. */
  dispose() {
    this.group.removeFromParent()
    for (const w of this.workers) w.root.removeFromParent()
    for (const { mesh } of this.drawn) mesh.geometry.dispose()
    this.drawn = []
  }
}

/** You: one of them, to look at. That is the disguise. */
export const SKINS = [
  ['Pink', '#ff6fae'], ['Red', '#f0402f'], ['Orange', '#ff7424'], ['Amber', '#ffab1f'], ['Lime', '#c6e82e'], ['Green', '#67c42e'],
  ['Teal', '#19c8b4'], ['Sky', '#74cdff'], ['Blue', '#1f6dff'], ['Purple', '#8f3fe0'], ['Lilac', '#c9a4ff'], ['White', '#f0ece2'],
] as const
export const SUITS = [
  ['Navy', '#22418c'], ['Charcoal', '#33323a'], ['Forest', '#2f5f22'], ['Plum', '#5b2468'], ['Brick', '#8a2f22'], ['Sand', '#b08d5a'],
] as const
export interface Look { skin: string; suit: string }

export const FIRST_LOOK: Look = Object.freeze({ skin: SKINS[0][1], suit: SUITS[0][1] })

function sanitizeLook(l: Partial<Look> | null | undefined): Look {
  const obj = l && typeof l === 'object' ? l : null
  return {
    skin: SKINS.find(([, c]) => c === obj?.skin)?.[1] ?? FIRST_LOOK.skin,
    suit: SUITS.find(([, c]) => c === obj?.suit)?.[1] ?? FIRST_LOOK.suit,
  }
}

/** Reads a look back from storage, falling back a field at a time. */
export function readLook(raw: string | null): Look {
  if (typeof raw !== 'string') return FIRST_LOOK
  try {
    const clean = raw.startsWith('\uFEFF') ? raw.slice(1) : raw
    return sanitizeLook(JSON.parse(clean) as Partial<Look> | null)
  } catch {
    return FIRST_LOOK
  }
}

export interface Hero {
  root: THREE.Object3D
  /** The drawn body. It goes in the scene beside `root`, which places it. */
  drawn: THREE.Object3D
  dress(look: Look, hat: HatId | null): void
  carry(on: boolean): void
  pose(time: number, speed: number, air: number, sitting: boolean): void
  dispose?(): void
}

/** The top of a mascot's head, and how much further up each hat pushes the blob. */
const TOP = 1.49
const HAT_LIFT: Record<HatId, number> = { party: 0.72, hard: 0.24, phones: 0.06, top: 0.6, halo: 0.05, crown: 0.36 }

const HAT: Record<HatId, (b: Batch) => void> = {
  party(b) {
    b.add('cloth', new THREE.ConeGeometry(0.27, 0.66, 18), '#ff5a7a', 0, 0.3, 0)
    for (const [y, r] of [[0.12, 0.22], [0.32, 0.14]]) b.add('cloth', new THREE.TorusGeometry(r, 0.03, 6, 18), '#ffe14d', 0, y, 0, Math.PI / 2)
    b.add('gloss', new THREE.SphereGeometry(0.09, 12, 8), '#ffe14d', 0, 0.65, 0)
  },
  hard(b) {
    b.add('gloss', new THREE.SphereGeometry(0.44, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, 0.8, 0.95), '#ffc400', 0, -0.06, 0)
    b.add('gloss', new THREE.CylinderGeometry(0.52, 0.54, 0.05, 24).scale(1, 1, 1.05), '#ffc400', 0, -0.06, 0.05)
    b.box('gloss', '#ffd84d', 0.12, 0.1, 0.8, 0, 0.27, 0)
  },
  phones(b) {
    b.add('gloss', new THREE.TorusGeometry(0.52, 0.05, 8, 24, Math.PI), '#23262f', 0, -0.36, 0)
    for (const s of [-1, 1]) {
      b.add('gloss', new THREE.CylinderGeometry(0.2, 0.2, 0.16, 20), '#ff4f7b', s * 0.52, -0.42, 0, 0, 0, Math.PI / 2)
      b.add('glow', new THREE.TorusGeometry(0.13, 0.02, 6, 20), '#7fe9ff', s * 0.61, -0.42, 0, 0, Math.PI / 2)
    }
  },
  top(b) {
    b.add('cloth', new THREE.CylinderGeometry(0.33, 0.29, 0.58, 24), '#1d1e26', 0, 0.28, 0)
    b.add('cloth', new THREE.CylinderGeometry(0.5, 0.5, 0.05, 28), '#1d1e26', 0, 0, 0)
    b.add('cloth', new THREE.CylinderGeometry(0.302, 0.297, 0.12, 24), '#c0283a', 0, 0.09, 0)
  },
  halo(b) {
    b.add('glow', new THREE.TorusGeometry(0.34, 0.045, 10, 36), '#ffe28a', 0, 0.36, 0, Math.PI / 2, 0.16, 0, 1.7)
  },
  crown(b) {
    b.add('metal', new THREE.CylinderGeometry(0.34, 0.3, 0.2, 20, 1, true), '#ffcf3a', 0, 0.06, 0, 0, 0, 0, 1.3)
    b.add('metal', new THREE.TorusGeometry(0.3, 0.04, 8, 24), '#ffcf3a', 0, -0.03, 0, Math.PI / 2, 0, 0, 1.3)
    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2
      b.add('metal', new THREE.ConeGeometry(0.09, 0.26, 4), '#ffcf3a', Math.cos(a) * 0.32, 0.27, Math.sin(a) * 0.32, 0, 0, 0, 1.3)
      b.add('gloss', new THREE.SphereGeometry(0.045, 8, 6), i % 2 ? '#ff4f7b' : '#4cc9ff', Math.cos(a) * 0.34, 0.41, Math.sin(a) * 0.34)
    }
  },
}

export function buildHero(materials: Materials): Hero & { dispose(): void } {
  const crowd = new Crowd([{ livery: 'blue', carry: 'crate' }], materials)
  const [me] = crowd.workers
  me.carry = null
  let hatOn: THREE.Object3D | null = null
  return {
    root: me.root,
    drawn: crowd.group,
    carry(on) { me.carry = on ? 'crate' : null },
    dress(look, hat) {
      const safeLook = sanitizeLook(look)
      crowd.dye(safeLook.skin, safeLook.suit)
      hatOn?.traverse((o) => { if (o instanceof THREE.Mesh) o.geometry.dispose() })
      hatOn?.removeFromParent()
      hatOn = null
      const validHat = hat && Object.hasOwn(HAT, hat) ? hat : null
      me.blobAt = 1.84 + (validHat ? HAT_LIFT[validHat] : 0)
      if (!validHat) return
      const b = new Batch()
      HAT[validHat](b)
      hatOn = b.build(materials)
      b.dispose()
      hatOn.position.y = TOP
      me.trunk.add(hatOn)
    },
    pose(time, speed, air, sitting) {
      me.pose(time, speed, 0, { air, sitting })
      crowd.group.visible = me.root.visible
      crowd.sync()
    },
    dispose() {
      hatOn?.traverse((o) => { if (o instanceof THREE.Mesh) o.geometry.dispose() })
      hatOn?.removeFromParent()
      hatOn = null
      crowd.dispose()
    },
  }
}

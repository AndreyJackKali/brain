import * as THREE from 'three'
import { Batch } from './kit'
import type { Materials } from './materials'

/** Bodies: mine, from the character sheet, and the workers', who are the same egg in a uniform. */

type V3 = [number, number, number]

const smin = (a: number, b: number, k: number) => {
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

/** The half-moon smile, with a tongue in it. */
function mouth(b: Batch, material: 'gloss', size = 1) {
  const half = new THREE.SphereGeometry(0.1 * size, 20, 12, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2).scale(1, 1, 0.24)
  const lid = new THREE.CircleGeometry(0.1 * size, 20).rotateX(-Math.PI / 2).scale(1, 1, 0.24)
  b.add(material, half, '#2a0d0c').add(material, lid, '#2a0d0c')
  b.add(material, flat(0.052 * size, 1.1, 0.62, 0.3), '#ff6b62', 0, -0.055 * size, 0.014)
}

export interface Teeny {
  root: THREE.Group
  /** speed 0 to 1 is standing to running. */
  pose(time: number, speed: number, air: number, mood: 'happy' | 'cross' | 'shock'): void
}

const paint = (geometry: THREE.BufferGeometry, color: string) => new Batch().add('skin', geometry, color).geometry('skin')

export function buildTeeny(materials: Materials, tint = YELLOW): Teeny {
  const root = new THREE.Group()
  const trunk = new THREE.Group()
  root.add(trunk)
  const put = (parent: THREE.Object3D, geometry: THREE.BufferGeometry, material: THREE.Material) => {
    const mesh = new THREE.Mesh(geometry, material)
    mesh.castShadow = mesh.receiveShadow = true
    parent.add(mesh)
    return mesh
  }
  put(trunk, paint(wrap(body, [0, 0.66, 0]), tint), materials.skin)
  const ball = put(trunk, paint(new THREE.SphereGeometry(0.265, 36, 26), tint), materials.skin)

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
    shoulder.position.set(s * 0.47, 0.86, 0)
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
    trunk.add(shoulder)
    return shoulder
  })

  let ballSwing = 0
  return {
    root,
    pose(time, speed, air, mood) {
      const step = time * 11
      const go = Math.min(1, speed)
      const breathe = Math.sin(time * 2.2) * 0.012
      const squash = Math.abs(Math.sin(step)) * 0.08 * go
      trunk.position.y = Math.abs(Math.sin(step)) * 0.13 * go
      trunk.rotation.z = Math.sin(step) * 0.13 * go
      trunk.rotation.y = Math.sin(step) * 0.16 * go
      trunk.rotation.x = 0.12 * go
      const stretch = air * 0.12
      trunk.scale.set(1 - squash * 0.4 - stretch * 0.5 - breathe, 1 + squash + stretch + breathe, 1 - squash * 0.4 - stretch * 0.5 - breathe)
      ballSwing += (Math.sin(step - 0.9) * go - ballSwing) * 0.3
      ball.position.set(-ballSwing * 0.05, 1.6 + Math.sin(step * 2 - 0.6) * 0.02 * go, -0.03 * go)
      arms.forEach((arm, i) => {
        const s = i ? 1 : -1
        arm.rotation.z = s * (0.3 + air * 1.3 + go * 0.28)
        arm.rotation.x = Math.sin(step) * 0.9 * go * s
      })
      const blink = time % 3.7 > 3.58 ? 0.08 : 1
      eyes.forEach((eye) => eye.scale.set(1, (mood === 'shock' ? 1.18 : 1) * blink, 1))
      smile.visible = mood !== 'shock'
      smile.scale.setScalar(mood === 'cross' ? 0.7 : 1)
      gasp.visible = mood === 'shock'
      brows.forEach((b) => { b.visible = mood === 'cross' })
    },
  }
}

export type Livery = 'blue' | 'amber' | 'green' | 'purple' | 'warden'

const SKIN: Record<Livery, string> = { blue: '#1f6dff', amber: '#ffab1f', green: '#67c42e', purple: '#8f3fe0', warden: '#c9cdd6' }
const SUIT: Record<Livery, string> = { blue: '#173a86', amber: '#33323a', green: '#2f5f22', purple: '#3d1f63', warden: '#101116' }

export type Carry = 'crate' | 'tablet' | null

/** The shapes the workers share. White here means "whatever colour the worker is". */
function workerParts() {
  const w = '#ffffff'
  const skin = new Batch()
    .add('skin', new THREE.SphereGeometry(0.46, 32, 24).scale(1, 1.04, 0.95), w, 0, 1.08, 0)
    .add('skin', new THREE.SphereGeometry(0.13, 16, 12).scale(1, 0.85, 1), w, 0, 1.62, 0)
    .add('skin', new THREE.TorusGeometry(0.12, 0.045, 8, 18), w, 0, 1.55, 0, Math.PI / 2)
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
    skin: skin.geometry('skin'), suit: suit.geometry('cloth'), face: face.geometry('gloss'), shades: shades.geometry('gloss'),
    arm: arm.geometry('cloth'), hand: hand.geometry('skin'), leg: leg.geometry('cloth'),
    crate: crate.geometry('wood'), tablet: tablet.geometry('metal'),
  }
}

const DARK = '#6b4527'

export interface Worker {
  root: THREE.Object3D
  livery: Livery
  carry: Carry
  pose(time: number, speed: number, look: number): void
}

/** Everyone in uniform, drawn in nine calls however many there are. */
export class Crowd {
  readonly group = new THREE.Group()
  readonly workers: Worker[] = []
  private drawn: { mesh: THREE.InstancedMesh; nodes: THREE.Object3D[] }[] = []

  constructor(roster: { livery: Livery; carry: Carry }[], materials: Materials) {
    const nodes: Record<keyof ReturnType<typeof workerParts>, { node: THREE.Object3D; color: string }[]> = {
      skin: [], suit: [], face: [], shades: [], arm: [], hand: [], leg: [], crate: [], tablet: [],
    }
    for (const { livery, carry } of roster) {
      const root = new THREE.Object3D()
      const trunk = new THREE.Object3D()
      root.add(trunk)
      nodes.skin.push({ node: trunk, color: SKIN[livery] })
      nodes.suit.push({ node: trunk, color: SUIT[livery] })
      nodes[livery === 'warden' ? 'shades' : 'face'].push({ node: trunk, color: '#fff' })
      const limb = (part: 'arm' | 'leg', x: number, y: number, parent: THREE.Object3D) => {
        const node = new THREE.Object3D()
        node.position.set(x, y, 0)
        parent.add(node)
        nodes[part].push({ node, color: SUIT[livery] })
        if (part === 'arm') nodes.hand.push({ node, color: SKIN[livery] })
        return node
      }
      const arms = [-1, 1].map((s) => limb('arm', s * 0.44, 0.78, trunk))
      const legs = [-1, 1].map((s) => limb('leg', s * 0.19, 0.36, root))
      const held = new THREE.Object3D()
      held.position.set(0, 0.56, 0.68)
      trunk.add(held)
      if (carry) nodes[carry].push({ node: held, color: '#fff' })
      if (carry === 'tablet') { held.position.set(0, 0.66, 0.56); held.rotation.x = 0.7 }
      this.workers.push({
        root, livery, carry,
        pose(time, speed, look) {
          const step = time * 9
          const go = Math.min(1, speed)
          trunk.position.y = Math.abs(Math.sin(step)) * 0.06 * go + Math.sin(time * 2) * 0.008
          trunk.rotation.set(0, look, Math.sin(step) * 0.07 * go)
          legs.forEach((l, i) => { l.rotation.x = Math.sin(step + i * Math.PI) * 0.75 * go })
          arms.forEach((a, i) => {
            const s = i ? 1 : -1
            if (carry) {
              a.rotation.set(-1.15 + (carry === 'tablet' ? Math.sin(time * 6 + i * 2) * 0.07 : 0), 0, s * -0.18)
            } else a.rotation.set(Math.sin(step + i * Math.PI + Math.PI) * 0.7 * go, 0, s * 0.22)
          })
        },
      })
    }
    const parts = workerParts()
    const material = { skin: materials.skin, suit: materials.cloth, face: materials.gloss, shades: materials.gloss, arm: materials.cloth, hand: materials.skin, leg: materials.cloth, crate: materials.wood, tablet: materials.metal }
    for (const key of Object.keys(parts) as (keyof typeof parts)[]) {
      const list = nodes[key]
      if (!list.length) continue
      const mesh = new THREE.InstancedMesh(parts[key], material[key], list.length)
      list.forEach(({ color }, i) => mesh.setColorAt(i, new THREE.Color(color)))
      mesh.castShadow = mesh.receiveShadow = true
      mesh.frustumCulled = false
      this.group.add(mesh)
      this.drawn.push({ mesh, nodes: list.map((l) => l.node) })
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
}

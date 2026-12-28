import * as THREE from 'three'
import type { TodoId } from './activities'
import { buildTeeny, Crowd } from './bodies'
import type { Spot } from './fun'
import { Batch } from './kit'
import { byId, canStand, groundAt, platformAt, PROPS, slide } from './layout'
import type { Materials } from './materials'
import type { Sound } from './sound'
import { CAST_THOUGHTS, FIXTURES, fixtureLine, maker, pixel, weather, type CastId } from './story'

/** The ones with names of their own: senamakel, who drew the place, Drizzle, who reads weather, and who I live with. */

interface Needs {
  scene: THREE.Scene
  materials: Materials
  font: string
  sound: Sound
  say(who: string, text: string): void
  done(id: TodoId): void
  withTeeny(): boolean
}

const ball = (r: number, n = 16) => new THREE.SphereGeometry(r, n, Math.ceil(n * 0.7))

/** senamakel: a head taller than the rest, in round glasses, with a pencil always lost in the same place. */
function maker_(materials: Materials) {
  const crowd = new Crowd([{ livery: 'orange', carry: 'tablet' }], materials)
  crowd.dye('#ef9a5c', '#1f6f68')
  const b = new Batch()
  for (const s of [-1, 1]) {
    b.add('gloss', new THREE.TorusGeometry(0.125, 0.022, 8, 24), '#1b1c22', s * 0.17, 1.13, 0.47, 0, s * 0.3)
    b.box('gloss', '#1b1c22', 0.03, 0.03, 0.4, s * 0.4, 1.15, 0.24, s * 0.35)
  }
  b.box('gloss', '#1b1c22', 0.1, 0.025, 0.03, 0, 1.15, 0.5)
  // The pencil, and two rolls of drawings sticking out of the pack.
  b.add('wood', new THREE.CylinderGeometry(0.032, 0.032, 0.46, 6), '#ffc400', 0.47, 1.22, 0.02, 1.25, 0, -0.1)
  b.add('gloss', ball(0.036, 8), '#ff7a9a', 0.45, 1.29, -0.2)
  for (const [x, tilt] of [[-0.14, 0.18], [0.12, -0.14]]) {
    b.add('cloth', new THREE.CylinderGeometry(0.07, 0.07, 0.75, 12), '#f3ead6', x, 1.15, -0.5, -0.15, 0, tilt)
    b.add('cloth', new THREE.CylinderGeometry(0.073, 0.073, 0.08, 12), '#3d8bff', x, 1.15, -0.5, -0.15, 0, tilt)
  }
  const addons = b.build(materials)
  b.dispose()
  crowd.workers[0].trunk.add(addons)
  crowd.workers[0].root.scale.setScalar(1.18)
  return crowd
}

/** Drizzle: small, indigo, in a rain cape, with a cloud where everyone else has a blob. */
function drizzle(materials: Materials) {
  const crowd = new Crowd([{ livery: 'lilac', carry: null }], materials)
  crowd.dye('#6a5be0', '#e2b13c')
  const b = new Batch()
  b.add('gloss', new THREE.CylinderGeometry(0.42, 0.74, 0.5, 9, 1, true), '#f2c230', 0, 0.72, 0)
  b.add('gloss', new THREE.TorusGeometry(0.43, 0.06, 8, 24), '#d99f1c', 0, 0.96, 0, Math.PI / 2)
  for (let i = 0; i < 3; i++) b.add('gloss', ball(0.045, 10), '#5b2468', 0, 0.86 - i * 0.14, 0.57 + i * 0.07)
  const [me] = crowd.workers
  const cape = b.build(materials)
  b.dispose()
  me.trunk.add(cape)
  me.root.scale.setScalar(0.92)
  const cloud = new Batch()
  for (const [x, y, r] of [[-0.22, 0, 0.17], [0, 0.08, 0.23], [0.23, 0.01, 0.18]]) cloud.add('skin', ball(r), '#dfe6ff', x, y, 0)
  const over = cloud.build(materials)
  cloud.dispose()
  const drops = Array.from({ length: 5 }, (_, i) => {
    const drop = new THREE.Mesh(new THREE.OctahedronGeometry(0.035, 0).scale(1, 1.9, 1), new THREE.MeshBasicMaterial({ color: new THREE.Color(0.5, 1.2, 2.4) }))
    drop.position.set(-0.24 + i * 0.12, 0, ((i % 3) - 1) * 0.08)
    over.add(drop)
    return drop
  })
  me.trunk.add(over)
  // The cloud hides the blob it has instead.
  me.blobAt = 1.9
  return {
    crowd,
    tick(time: number) {
      const t = Number.isFinite(time) ? time : 0
      over.position.set(Math.sin(t * 0.7) * 0.06, 1.95 + Math.sin(t * 1.4) * 0.04, 0)
      drops.forEach((d, i) => {
        const phase = (((t * 0.7 + i * 0.37) % 1) + 1) % 1
        d.position.y = -0.1 - phase * 0.36
      })
    },
  }
}

/** Patch: a loaf on four legs, one ear up, with a small blob that thinks it's a tail. */
function dog(materials: Materials) {
  const root = new THREE.Group()
  const trunk = new THREE.Group()
  root.add(trunk)
  const coat = '#f4ead8'
  const spot = '#a5643a'
  const bodyBatch = new Batch()
    .add('skin', new THREE.CapsuleGeometry(0.27, 0.42, 8, 20).rotateX(Math.PI / 2), coat, 0, 0.44, -0.08)
    .add('skin', ball(0.2).scale(1, 0.75, 1.1), spot, 0.1, 0.6, -0.2)
    .add('cloth', new THREE.TorusGeometry(0.22, 0.045, 8, 22), '#e23b4e', 0, 0.62, 0.27, 1.05)
    .add('metal', new THREE.CylinderGeometry(0.06, 0.06, 0.02, 14), '#ffd23d', 0, 0.45, 0.46, Math.PI / 2)
  trunk.add(bodyBatch.build(materials))
  bodyBatch.dispose()
  const head = new Batch()
  head.add('skin', ball(0.3, 22).scale(1, 0.94, 0.95), coat)
  head.add('skin', ball(0.13).scale(1.05, 1.2, 0.5), spot, 0.13, 0.08, 0.2, 0, 0.5)
  head.add('skin', ball(0.15).scale(1.1, 0.75, 1), '#fff8ea', 0, -0.08, 0.25)
  head.add('gloss', ball(0.055, 12).scale(1.2, 0.85, 0.9), '#141216', 0, -0.02, 0.4)
  for (const s of [-1, 1]) head.add('gloss', ball(0.045, 12), '#141216', s * 0.13, 0.08, 0.27).add('gloss', ball(0.015, 8), '#ffffff', s * 0.13 + 0.012, 0.1, 0.31)
  head.add('gloss', ball(0.05, 10).scale(0.9, 0.5, 1.3), '#ff7a9a', 0.03, -0.18, 0.33)
  head.add('skin', ball(0.13).scale(0.6, 1.4, 0.4), spot, -0.29, -0.02, 0, 0, 0, -0.25)
  head.add('skin', ball(0.13).scale(0.6, 1.4, 0.4), coat, 0.23, 0.3, 0, 0, 0, -0.4)
  const face = head.build(materials)
  head.dispose()
  face.position.set(0, 0.83, 0.42)
  trunk.add(face)
  const legs = [[-1, 1], [1, 1], [-1, -1], [1, -1]].map(([x, z]) => {
    const legBatch = new Batch().add('skin', new THREE.CapsuleGeometry(0.075, 0.14, 6, 12), coat, 0, -0.12, 0)
    const leg = legBatch.build(materials)
    legBatch.dispose()
    leg.position.set(x * 0.15, 0.27, z * 0.24 - 0.06)
    root.add(leg)
    return leg
  })
  const tailBatch = new Batch().add('skin', ball(0.11), spot)
  const tail = tailBatch.build(materials)
  tailBatch.dispose()
  trunk.add(tail)
  return {
    root,
    pose(time: number, speed: number, joy: number, asleep: boolean) {
      const step = time * 15
      const go = Math.min(1, speed)
      trunk.position.y = asleep ? -0.2 : Math.abs(Math.sin(step)) * 0.07 * go + Math.abs(Math.sin(time * 9)) * 0.3 * joy
      trunk.rotation.z = Math.sin(time * 18) * 0.12 * joy
      legs.forEach((l, i) => {
        l.rotation.x = asleep ? (i < 2 ? -1.4 : 1.4) : Math.sin(step + (i % 3 ? Math.PI : 0)) * 0.8 * go
        l.position.y = asleep ? 0.12 : 0.27 + trunk.position.y * (joy > 0 ? 1 : 0)
      })
      face.rotation.set(asleep ? 0.55 : Math.sin(time * 1.3) * 0.06, asleep ? 0.5 : Math.sin(time * 0.8) * 0.25 * (1 - go), asleep ? 0 : Math.sin(time * 0.5) * 0.18)
      face.position.y = asleep ? 0.62 : 0.83
      const wag = asleep ? Math.sin(time * 1.2) * 0.03 : Math.sin(time * (9 + joy * 12)) * (0.12 + joy * 0.1)
      tail.position.set(wag, 0.72 + Math.sin(time * 2.1) * 0.03, -0.62)
    },
  }
}

/** How close Patch comes, and how far a hand reaches. A dog at heel can always be patted. */
export const HEEL = 2
export const PAT = 2.4

const near = (from: number, to: number, most: number) => {
  const base = Number.isFinite(from) ? from : 0
  if (!Number.isFinite(to) || !Number.isFinite(most) || most <= 0) return base
  const d = Math.atan2(Math.sin(to - base), Math.cos(to - base))
  return base + Math.max(-most, Math.min(most, d))
}

export function createCast({ scene, materials, font, sound, say, done, withTeeny }: Needs) {
  const { studio, omen, home } = byId
  const m = maker_(materials)
  const d = drizzle(materials)
  const girl = buildTeeny(materials, '#ff9dbb', { font, word: 'MINE', cloth: '#f1e7d6', trim: '#c9b79c', ink: '#d2436b' })
  girl.root.scale.setScalar(0.95)
  // A bow, off to one side.
  const bow = new Batch()
  for (const s of [-1, 1]) bow.add('cloth', ball(0.13).scale(1, 0.72, 0.5), '#e23b6b', s * 0.12, 0, 0, 0, 0, s * 0.35)
  bow.add('cloth', ball(0.06), '#b3244f', 0, 0, 0.03)
  const tied = bow.build(materials)
  bow.dispose()
  tied.position.set(0.24, 1.37, 0.12)
  tied.rotation.z = -0.45
  girl.trunk.add(tied)
  const pup = dog(materials)
  scene.add(m.workers[0].root, m.group, d.crowd.workers[0].root, d.crowd.group, girl.root, pup.root)

  const standing = [
    { id: 'senamakel' as const, root: m.workers[0].root, x: studio.x + 1.2, z: studio.z + 4.4, yaw: 1.5 },
    { id: 'drizzle' as const, root: d.crowd.workers[0].root, x: omen.x + 0.4, z: omen.z + 4.4, yaw: 2.1 },
    { id: 'pixel' as const, root: girl.root, x: home.x + 3.6, z: home.z + 5, yaw: 2.6 },
  ]
  for (const s of standing) {
    s.root.position.set(s.x, groundAt(s.x, s.z) ?? 0, s.z)
    s.root.rotation.y = s.yaw
  }

  const basket = PROPS.find((p) => p.kind === 'basket')!
  const bed = [home.x + basket.x, home.z + basket.z] as const
  const pet = { x: bed[0] as number, z: bed[1] as number, yaw: -0.7, speed: 0, joy: 0, awake: false, trail: [] as [number, number][] }
  pup.root.userData.head = 1.35
  let talks = 0
  let disposed = false

  const cast: { id: CastId; root: THREE.Object3D }[] = [...standing, { id: 'patch', root: pup.root }]

  return {
    /** Everyone a body bumps into. The dog gets out of the way. */
    solid: standing.map((s) => s.root),
    everyone: cast,
    think(id: CastId, pick: number) {
      if (!Object.hasOwn(CAST_THOUGHTS, id)) return ''
      const list = CAST_THOUGHTS[id]
      if (!list.length) return ''
      const i = Number.isFinite(pick) ? ((Math.floor(pick) % list.length) + list.length) % list.length : 0
      return list[i]
    },
    spots(found: string[]): Spot[] {
      const cleanFound = Array.isArray(found)
        ? [...new Set(found.filter((item): item is string => typeof item === 'string' && item.trim().length > 0))]
        : []
      const by = (i: number, prompt: string, act: () => void): Spot => ({ x: standing[i].x, z: standing[i].z, reach: 2.1, prompt, act })
      return [
        by(0, 'talk to senamakel', () => { done('studio'); say('senamakel', maker(cleanFound.length, talks++)) }),
        by(1, 'ask about tomorrow', () => { done('omen'); sound.pad(talks % 5); say('drizzle', weather(cleanFound, talks++)) }),
        by(2, 'talk to Pixel', () => say('pixel', pixel(talks++))),
        { x: pet.x, z: pet.z, reach: PAT, prompt: 'pat Patch', act() { pet.joy = 1; pet.awake = true; done('pat'); sound.spark(); say('patch', ['boof!', 'boof. boof boof.', 'hhhhhhh'][talks++ % 3]) } },
        ...FIXTURES.map((f): Spot => ({
          x: byId[f.on].x + f.x, z: byId[f.on].z + f.z, reach: f.reach, prompt: f.prompt,
          act() { sound.thud(); say(withTeeny() ? 'teeny' : 'a note from teeny', fixtureLine(f, talks++)) },
        })),
      ]
    },
    reset() {
      Object.assign(pet, { x: bed[0], z: bed[1], yaw: -0.7, speed: 0, joy: 0, awake: false, trail: [] })
      pup.root.position.set(pet.x, (groundAt(pet.x, pet.z) ?? 0) + 0.16, pet.z)
      pup.root.rotation.y = pet.yaw
      for (const s of standing) s.root.rotation.y = s.yaw
      talks = 0
    },
    tick(dt: number, clock: number, px: number, pz: number, playing: boolean) {
      if (!Number.isFinite(dt) || dt < 0 || !Number.isFinite(clock) || !Number.isFinite(px) || !Number.isFinite(pz)) return
      const inside = playing && platformAt(px, pz)?.id === 'home'
      if (inside) done('home')
      for (const s of standing) {
        const close = playing && Math.hypot(px - s.x, pz - s.z) < 4.5
        s.root.rotation.y = near(s.root.rotation.y, close ? Math.atan2(px - s.x, pz - s.z) : s.yaw, dt * 4)
      }
      m.workers[0].pose(clock, 0, Math.sin(clock * 0.5) * 0.14)
      m.sync()
      d.crowd.workers[0].pose(clock + 4, 0, Math.sin(clock * 0.7) * 0.2)
      d.crowd.sync()
      d.tick(clock)
      girl.pose(clock + 9, 0, 0, 'happy')

      // Patch follows footsteps round the house, and waits at the door when you go.
      if (inside) {
        const tail = pet.trail[pet.trail.length - 1]
        if (!tail || Math.hypot(tail[0] - px, tail[1] - pz) > 0.35) pet.trail.push([px, pz])
        if (pet.trail.length > 160) pet.trail.shift()
        if (Math.hypot(px - pet.x, pz - pet.z) < 5) pet.awake = true
      }
      const gap = Math.hypot(px - pet.x, pz - pet.z)
      let go = 0
      if (pet.awake && pet.trail.length) {
        // The nearest footstep it can walk to in an unobstructed line, then on along the rest.
        const clearLine = (tx: number, tz: number) => {
          const [sx, sz] = slide(pet.x, pet.z, tx - pet.x, tz - pet.z, 0.28)
          return Math.hypot(sx - tx, sz - tz) < 0.05
        }
        if (Math.hypot(pet.trail[0][0] - pet.x, pet.trail[0][1] - pet.z) > 2) {
          let best = -1
          let bestDist = Number.POSITIVE_INFINITY
          for (let k = 0; k < pet.trail.length; k++) {
            const dist = Math.hypot(pet.trail[k][0] - pet.x, pet.trail[k][1] - pet.z)
            if (dist < bestDist && clearLine(pet.trail[k][0], pet.trail[k][1])) {
              best = k
              bestDist = dist
            }
          }
          if (best > 0) pet.trail.splice(0, best)
        }
        while (pet.trail.length > 1 && Math.hypot(pet.trail[0][0] - pet.x, pet.trail[0][1] - pet.z) < 0.3) pet.trail.shift()
        const [tx, tz] = pet.trail[0]
        const far = Math.hypot(tx - pet.x, tz - pet.z)
        if (gap > HEEL && far > 0.05) {
          go = Math.min(8.5, 2.5 + (gap - HEEL) * 3)
          const step = Math.min(far, go * dt)
          const [nx, nz] = slide(pet.x, pet.z, ((tx - pet.x) / far) * step, ((tz - pet.z) / far) * step, 0.28)
          if (canStand(nx, nz, 0.28)) {
            pet.x = nx
            pet.z = nz
          }
          pet.yaw = near(pet.yaw, Math.atan2(tx - pet.x, tz - pet.z), dt * 10)
        }
      }
      if (!go && pet.awake) pet.yaw = near(pet.yaw, Math.atan2(px - pet.x, pz - pet.z), dt * 5)
      pet.speed += (go - pet.speed) * Math.min(1, dt * 9)
      pet.joy = Math.max(0, pet.joy - dt * 0.6)
      pup.root.position.set(pet.x, (groundAt(pet.x, pet.z) ?? 0) + (pet.awake ? 0 : 0.16), pet.z)
      pup.root.rotation.y = pet.yaw
      pup.pose(clock, pet.speed / 4, pet.joy, !pet.awake)
    },
    dog: () => [pet.x, pet.z] as [number, number],
    dispose() {
      if (disposed) return
      disposed = true
      const sharedSet = new Set<THREE.Material>(Object.values(materials))
      const roots: THREE.Object3D[] = [m.workers[0].root, m.group, d.crowd.workers[0].root, d.crowd.group, girl.root, pup.root]
      const geos = new Set<THREE.BufferGeometry>()
      const mats = new Set<THREE.Material>()
      for (const r of roots) {
        r.removeFromParent()
        r.traverse((o) => {
          if (o instanceof THREE.Mesh) {
            geos.add(o.geometry)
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
      }
      for (const geo of geos) geo.dispose()
      for (const mat of mats) mat.dispose()
    },
  }
}

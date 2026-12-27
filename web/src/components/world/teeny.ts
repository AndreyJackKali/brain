import * as THREE from 'three'
import type { buildTeeny } from './bodies'
import { shiftAt, type Shift } from './day'
import { byId, groundAt } from './layout'
import { findPath } from './paths'
import { textBoard, writing, type Fonts } from './textures'

/** Me, getting on with it: to work by the clock, or along with you if you ask. */

/** Where I stand to say hello when you come in. */
export const HELLO: readonly [number, number] = Object.freeze([2.7, 6.4])
const STROLL = 3.9
const HURRY = 6.6
/** Nearer than this and I look at you, not at the screen. */
export const POLITE = 3.4
const MAX_TRAIL = 160

const turnTo = (from: number, to: number, most: number) => {
  const base = Number.isFinite(from) ? from : 0
  if (!Number.isFinite(to) || !Number.isFinite(most) || most <= 0) return base
  const d = Math.atan2(Math.sin(to - base), Math.cos(to - base))
  return base + Math.max(-most, Math.min(most, d))
}

export function createTeeny({ body, fonts, now = () => Date.now() }: { body: ReturnType<typeof buildTeeny>; fonts: Fonts; now?: () => number }) {
  const safeNow = () => {
    try {
      const value = now()
      return Number.isFinite(value) ? value : 0
    } catch {
      return 0
    }
  }
  let shift: Shift = shiftAt(safeNow())
  let path: [number, number][] = []
  /** Which shift `path` leads to. */
  let bound = ''
  let pace = STROLL
  let following = false
  let hello = 0
  let look = 0
  let searched = false
  let trail: [number, number][] = []
  let bed = 0
  const place = () => {
    const { duty } = shift
    return [byId[duty.on].x + duty.x, byId[duty.on].z + duty.z] as [number, number]
  }
  const me = { x: 0, z: 0, yaw: shift.duty.yaw, speed: 0 }
  const clockIn = () => {
    ;[me.x, me.z] = place()
    me.yaw = shift.duty.yaw
    me.speed = 0
    path = []
    searched = false
    bound = shift.key
  }
  clockIn()

  // The screen I work at. It hangs in the air in front of me, wherever I am.
  const board = textBoard([], fonts, '#04121f')
  const screen = new THREE.Group()
  const faces: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>[] = []
  for (const back of [false, true]) {
    const face = new THREE.Mesh(
      new THREE.PlaneGeometry(1.5, 1.03),
      new THREE.MeshBasicMaterial({ map: board.texture, transparent: true, opacity: 0.92 }),
    )
    face.rotation.y = back ? Math.PI : 0
    faces.push(face)
    screen.add(face)
  }
  // Off one shoulder, so it can be read past me.
  screen.position.set(1.05, 1.8, 0.75)
  screen.rotation.y = 0.45
  screen.scale.setScalar(0)
  body.root.add(screen)
  let painted = ''
  let disposed = false

  /** Walks towards a point. True once there. */
  const step = (tx: number, tz: number, speed: number, dt: number) => {
    const d = Math.hypot(tx - me.x, tz - me.z)
    me.speed += (speed - me.speed) * Math.min(1, dt * 8)
    const s = Math.min(d, me.speed * dt)
    if (d > 0.001) {
      me.yaw = turnTo(me.yaw, Math.atan2(tx - me.x, tz - me.z), dt * 9)
      me.x += ((tx - me.x) / d) * s
      me.z += ((tz - me.z) / d) * s
    }
    return d - s < 0.06
  }

  const along = (speed: number, dt: number) => {
    if (path.length && step(path[0][0], path[0][1], speed, dt)) {
      path.shift()
      if (!path.length) searched = false
    }
  }

  const follow = (dt: number, px: number, pz: number) => {
    if (!Number.isFinite(px) || !Number.isFinite(pz)) {
      me.speed *= Math.exp(-dt * 9)
      return
    }
    const gap = Math.hypot(px - me.x, pz - me.z)
    if (gap > 7) {
      // Too far to see footsteps: work out a way, and keep checking it.
      look -= dt
      if (look <= 0 || (!path.length && !searched)) {
        path = findPath([me.x, me.z], [px, pz])
        look = 1
        searched = true
      }
      trail = []
      along(HURRY * 1.45, dt)
      return
    }
    path = []
    searched = false
    const tail = trail[trail.length - 1]
    if (!tail || Math.hypot(tail[0] - px, tail[1] - pz) > 0.35) {
      trail.push([px, pz])
      if (trail.length > MAX_TRAIL) trail.shift()
    }
    while (trail.length > 1 && Math.hypot(trail[0][0] - me.x, trail[0][1] - me.z) < 0.3) trail.shift()
    if (gap > 1.9 && Math.hypot(trail[0][0] - me.x, trail[0][1] - me.z) > 0.02) step(trail[0][0], trail[0][1], Math.min(HURRY * 1.45, 2 + (gap - 1.9) * 3.2), dt)
    else {
      me.speed *= Math.exp(-dt * 9)
      me.yaw = turnTo(me.yaw, Math.atan2(px - me.x, pz - me.z), dt * 9)
    }
  }

  return {
    me,
    shift: () => shift,
    following: () => following,
    /** At it, rather than on the way. */
    working: () => !following && hello <= 0 && !path.length && bound === shift.key,
    /** Puts me by the way in, to say hello before I go to work. */
    greet(seconds: number) {
      ;[me.x, me.z] = HELLO
      me.speed = 0
      path = []
      searched = false
      bound = ''
      hello = Number.isNaN(seconds) ? 0 : Math.max(0, seconds)
      bed = 0
      following = false
    },
    follow(on: boolean) {
      following = Boolean(on)
      hello = 0
      path = []
      searched = false
      trail = []
      bound = ''
      look = 0
    },
    /** Straight to a spot beside you. */
    fetch() {
      ;[me.x, me.z] = HELLO
      me.speed = 0
      hello = 0
      path = []
      searched = false
      trail = []
      bound = ''
      bed = 0
      look = 0
    },
    dispose() {
      if (disposed) return
      disposed = true
      body.root.remove(screen)
      for (const face of faces) {
        face.geometry.dispose()
        face.material.dispose()
      }
      board.texture.dispose()
    },
    tick(dt: number, clock: number, px: number, pz: number, there: boolean, mood: 'happy' | 'cross' | 'shock') {
      const stepDt = Number.isFinite(dt) && dt > 0 ? dt : 0
      const safeClock = Number.isFinite(clock) ? clock : 0
      const hasPlayer = there && Number.isFinite(px) && Number.isFinite(pz)
      shift = shiftAt(safeNow())
      if (!Number.isFinite(me.x) || !Number.isFinite(me.z)) {
        ;[me.x, me.z] = place()
        path = []
        searched = false
        trail = []
        bound = shift.key
      }
      if (!Number.isFinite(me.yaw)) me.yaw = shift.duty.yaw
      if (!Number.isFinite(me.speed) || me.speed < 0) me.speed = 0
      hello = Math.max(0, hello - stepDt)
      const gap = hasPlayer ? Math.hypot(px - me.x, pz - me.z) : Infinity
      if (following) follow(stepDt, px, pz)
      else if (hello > 0) {
        me.speed *= Math.exp(-stepDt * 9)
        me.yaw = turnTo(me.yaw, hasPlayer ? Math.atan2(px - me.x, pz - me.z) : -1.5, stepDt * 9)
      } else {
        if (bound !== shift.key) {
          bound = shift.key
          path = findPath([me.x, me.z], place())
          const far = path.reduce((sum, [x, z], i) => sum + Math.hypot(x - (path[i - 1]?.[0] ?? me.x), z - (path[i - 1]?.[1] ?? me.z)), 0)
          pace = far > 30 ? HURRY : STROLL
          // Boxed in, which shouldn't happen: be there instead.
          if (!path.length) clockIn()
        }
        if (path.length) along(pace, stepDt)
        else {
          me.speed *= Math.exp(-stepDt * 9)
          me.yaw = turnTo(me.yaw, gap < POLITE && !shift.duty.asleep ? Math.atan2(px - me.x, pz - me.z) : shift.duty.yaw, stepDt * 6)
        }
      }

      const busy = !following && hello <= 0 && !path.length
      bed += ((busy && shift.duty.asleep ? 1 : 0) - bed) * Math.min(1, stepDt * 3)
      if (bed < 0.01) bed = 0
      const { home } = byId
      const floor = groundAt(me.x, me.z) ?? 0
      body.root.position.set(me.x + (home.x - 7.6 - me.x) * bed, floor + Math.sin(bed * Math.PI) * 0.8 + bed * 1.02, me.z + (home.z - 7.6 - me.z) * bed)
      // Flat on my back, head on the pillow.
      body.root.rotation.set(-Math.PI / 2 * bed, me.yaw * (1 - bed), 0)
      body.pose(safeClock + 1, me.speed / 4.6, 0, mood)

      const lines = shift.screen.join('\n')
      if (busy && lines && lines !== painted) {
        painted = lines
        board.repaint(writing(shift.screen.map((text, i): [string, string] => [text, i ? '#cfe8ff' : '#ffd23d']), fonts, '#04121f'))
      }
      const size = screen.scale.x + ((busy && lines && gap > POLITE ? 1 : 0) - screen.scale.x) * Math.min(1, stepDt * 7)
      screen.scale.setScalar(size < 0.01 ? 0 : size)
      screen.visible = size >= 0.01
      screen.position.y = 1.8 + Math.sin(safeClock * 1.7) * 0.03
    },
  }
}

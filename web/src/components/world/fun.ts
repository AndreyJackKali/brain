import * as THREE from 'three'
import {
  BALL_RADIUS, BALL_START, BEDS, COUNTER, GROW_SECONDS, JAM_POST, jamNotes, kick, newJam, nextDrop, PAD_RADIUS, PADS, PICKUP, PITCH, pressPad,
  RING_REACH, RINGS, roll, RUN_PAR, RUN_START, SEAT, SPARKS, stranded, tend, type Ball, type Bed, type Jam, type TodoId,
} from './activities'
import type { Hero } from './bodies'
import { Batch } from './kit'
import { byId, groundAt, platformAt, type PlatformId } from './layout'
import type { Materials } from './materials'
import type { Sound } from './sound'
import { LINES } from './story'

/** The things to do, drawn and running. The rules are in activities.ts. */

/** Somewhere E does something. */
export interface Spot { x: number; z: number; reach: number; prompt: string; act(): void }

interface Needs {
  scene: THREE.Scene
  materials: Materials
  hero: Hero
  sound: Sound
  say(who: string, text: string): void
  award(sparks: number): void
  done(id: TodoId): void
  /** Whether Teeny is close enough to say something. */
  withTeeny(): boolean
  shop(): void
}

/** A shaft of light over something worth walking to: bright in the middle, gone at the edges. */
export function lightShaft(color: [number, number, number], wide = 1) {
  const safeWide = Number.isFinite(wide) && wide > 0 ? wide : 1
  const safeColor: [number, number, number] = [
    Number.isFinite(color[0]) ? color[0] : 0,
    Number.isFinite(color[1]) ? color[1] : 0,
    Number.isFinite(color[2]) ? color[2] : 0,
  ]
  return new THREE.Mesh(
    new THREE.CylinderGeometry(0.2 * safeWide, 0.42 * safeWide, 12, 16, 1, true).translate(0, 6, 0),
    new THREE.ShaderMaterial({
      uniforms: { uColor: { value: new THREE.Vector3(...safeColor) } },
      transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
      vertexShader: 'varying vec2 vUv; varying vec3 vN; varying vec3 vV; void main(){ vUv=uv; vN=normalMatrix*normal; vec4 mv=modelViewMatrix*vec4(position,1.0); vV=-mv.xyz; gl_Position=projectionMatrix*mv; }',
      fragmentShader: 'uniform vec3 uColor; varying vec2 vUv; varying vec3 vN; varying vec3 vV; void main(){ float f=1.0-vUv.y; float c=clamp(abs(dot(normalize(vN),normalize(vV))),0.0,1.0); gl_FragColor=vec4(uColor*f*f*c*c*c*smoothstep(0.0,0.06,vUv.y)*0.32,1.0); }',
    }),
  )
}

const PAD_COLORS = ['#ff4f7b', '#ffb02e', '#6fdc3c', '#2fc4ff', '#a06bff']
const PETALS = ['#ff6fae', '#ffd23d', '#74cdff', '#ff7a4a', '#c9a4ff', '#ffffff']

export function createFun({ scene, materials, hero, sound, say, award, done, withTeeny, shop }: Needs) {
  const group = new THREE.Group()
  scene.add(group)
  const floor = (x: number, z: number) => groundAt(x, z) ?? 0
  const m = new THREE.Matrix4()
  const q = new THREE.Quaternion()
  const up = new THREE.Vector3(0, 1, 0)

  const ownedGeometries: THREE.BufferGeometry[] = []
  const ownedMaterials: THREE.Material[] = []
  const trackGroupGeometries = (root: THREE.Object3D) => {
    root.traverse((node) => {
      if (node instanceof THREE.Mesh) ownedGeometries.push(node.geometry)
    })
  }
  const addAndDispose = (
    batch: Batch,
    mat: Parameters<Batch['add']>[0],
    geo: THREE.BufferGeometry,
    color: THREE.ColorRepresentation,
    x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, gain = 1,
  ) => {
    batch.add(mat, geo, color, x, y, z, rx, ry, rz, gain)
    geo.dispose()
  }

  // --- loose sparks
  const sparksGeo = new THREE.OctahedronGeometry(0.17, 0).scale(0.75, 1.25, 0.75)
  const sparksMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(2.4, 1.5, 0.3) })
  ownedGeometries.push(sparksGeo)
  ownedMaterials.push(sparksMat)
  const sparks = new THREE.InstancedMesh(sparksGeo, sparksMat, SPARKS.length)
  sparks.frustumCulled = false
  group.add(sparks)
  const taken = new Set<number>()

  // --- JAM
  const pads = PADS.map(([x, z], i) => {
    const material = new THREE.MeshStandardMaterial({ color: new THREE.Color(PAD_COLORS[i]).multiplyScalar(0.45), emissive: PAD_COLORS[i], emissiveIntensity: 0.25, roughness: 0.25 })
    const padGeo = new THREE.CylinderGeometry(PAD_RADIUS, PAD_RADIUS + 0.06, 0.12, 40)
    const pad = new THREE.Mesh(padGeo, material)
    pad.position.set(x, floor(x, z) + 0.05, z)
    pad.receiveShadow = true
    const rimGeo = new THREE.TorusGeometry(PAD_RADIUS + 0.06, 0.06, 8, 40).rotateX(Math.PI / 2)
    const rim = new THREE.Mesh(rimGeo, materials.gloss)
    rim.geometry.setAttribute('color', new THREE.BufferAttribute(new Float32Array(rim.geometry.getAttribute('position').count * 3).fill(0.12), 3))
    ownedGeometries.push(padGeo, rimGeo)
    ownedMaterials.push(material)
    pad.add(rim)
    group.add(pad)
    return { material, glow: 0 }
  })
  let jam: Jam | null = null
  let jamMode: 'show' | 'play' = 'show'
  let jamClock = 0
  let shown = 0
  let under = -1
  const light = (i: number) => { pads[i].glow = 1; sound.pad(i) }
  const showTune = (wait: number) => { jamMode = 'show'; jamClock = -wait; shown = 0 }

  // --- GROW
  const beds = BEDS.map(([x, z], i) => {
    const flower = new Batch()
    addAndDispose(flower, 'leaf', new THREE.CylinderGeometry(0.045, 0.07, 1.5, 8), '#4f9a35', 0, 0.75, 0)
    for (const s of [-1, 1]) addAndDispose(flower, 'leaf', new THREE.SphereGeometry(0.3, 12, 8).scale(1, 0.24, 0.5), '#7fcf45', s * 0.28, 0.5 + s * 0.09, 0, 0, 0, s * 0.5)
    for (let k = 0; k < 8; k++) {
      const a = (k / 8) * Math.PI * 2
      addAndDispose(flower, 'leaf', new THREE.SphereGeometry(0.24, 12, 8).scale(0.6, 1.1, 0.22), PETALS[i], Math.cos(a) * 0.32, 1.68 + Math.sin(a) * 0.32, 0.03, 0, 0, a - Math.PI / 2, 1.15)
    }
    addAndDispose(flower, 'glow', new THREE.SphereGeometry(0.2, 16, 12).scale(1, 1, 0.5), '#ffd76a', 0, 1.68, 0.08, 0, 0, 0, 1.2)
    const plant = flower.build(materials)
    flower.dispose()
    trackGroupGeometries(plant)
    plant.position.set(x, floor(x, z) + 0.36, z)
    plant.rotation.set(-0.25, 0.6, 0)
    plant.visible = false
    group.add(plant)
    return { x, z, plant, state: 'bare' as Bed, clock: 0 }
  })

  // --- PLAY
  const ballSkin = new Batch()
  addAndDispose(ballSkin, 'gloss', new THREE.IcosahedronGeometry(BALL_RADIUS, 4), '#f6f1e6')
  const spots20Geo = new THREE.IcosahedronGeometry(BALL_RADIUS * 0.985, 0)
  const spots20 = spots20Geo.getAttribute('position')
  for (let i = 0; i < spots20.count; i += 3) {
    const at = new THREE.Vector3().fromBufferAttribute(spots20, i)
    const spot = new THREE.CircleGeometry(0.13, 5).applyQuaternion(q.setFromUnitVectors(new THREE.Vector3(0, 0, 1), at.clone().normalize()))
    addAndDispose(ballSkin, 'gloss', spot, '#ff4f7b', at.x * 1.025, at.y * 1.025, at.z * 1.025)
  }
  spots20Geo.dispose()
  const ballMesh = ballSkin.build(materials)
  ballSkin.dispose()
  trackGroupGeometries(ballMesh)
  group.add(ballMesh)
  const ball: Ball = { x: BALL_START[0], z: BALL_START[1], vx: 0, vz: 0 }
  let restart = 0
  let stuck = 0
  const spin = new THREE.Vector3()

  // --- RUN
  const ringShape = new THREE.TorusGeometry(1.75, 0.09, 10, 44)
  ownedGeometries.push(ringShape)
  const rings = RINGS.map(([x, z], i) => {
    const material = new THREE.MeshBasicMaterial({ transparent: true })
    ownedMaterials.push(material)
    const ring = new THREE.Mesh(ringShape, material)
    const [ax, az] = RINGS[Math.max(0, i - 1)]
    const [bx, bz] = RINGS[Math.min(RINGS.length - 1, i + 1)]
    ring.position.set(x, floor(x, z) + 1.7, z)
    ring.rotation.y = Math.atan2(bx - ax, bz - az)
    ring.visible = false
    group.add(ring)
    return { ring, material }
  })
  let running = -1
  let runClock = 0
  let best = Infinity

  // --- SHIP
  const beam = lightShaft([1, 0.7, 0.15], 2.2)
  const markGeo = new THREE.TorusGeometry(0.95, 0.06, 8, 40).rotateX(Math.PI / 2)
  const markMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(2.4, 1.6, 0.4) })
  const mark = new THREE.Mesh(markGeo, markMat)
  ownedGeometries.push(beam.geometry, markGeo)
  ownedMaterials.push(beam.material as THREE.Material, markMat)
  beam.add(mark)
  beam.visible = false
  group.add(beam)
  let drop: ReturnType<typeof nextDrop> | null = null
  let last: PlatformId | null = null
  let delivered = 0
  let shipClock = 0

  // --- REST
  const flames = [0, 1, 2, 3].map((i) => {
    const flame = new THREE.Mesh(
      new THREE.ConeGeometry(0.3 - i * 0.05, 1.1 - i * 0.12, 7).translate(0, 0.45, 0),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(...([[2.6, 0.5, 0.06], [2.8, 1, 0.12], [3, 1.6, 0.3], [2.6, 0.7, 0.08]] as const)[i]), transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false }),
    )
    ownedGeometries.push(flame.geometry)
    ownedMaterials.push(flame.material)
    flame.position.set(byId.nap.x - 2.8 + Math.cos(i * 2.1) * 0.15, byId.nap.y + 0.2, byId.nap.z + 2.8 + Math.sin(i * 2.1) * 0.15)
    group.add(flame)
    return flame
  })
  let sitting = false
  let disposed = false

  const spots = (): Spot[] => {
    if (disposed) return []
    const list: Spot[] = [
      { x: COUNTER[0], z: COUNTER[1], reach: 1.9, prompt: 'look at the hats', act: shop },
      {
        x: SEAT[0], z: SEAT[1], reach: 1.6, prompt: sitting ? 'get up' : 'sit by the fire',
        act() { sitting = !sitting; if (sitting) { done('rest'); if (withTeeny()) say('teeny', LINES.rest) } },
      },
    ]
    if (!jam) list.push({ x: JAM_POST[0], z: JAM_POST[1], reach: 1.5, prompt: 'start the tune', act() { jam = newJam(Math.random); showTune(0.7) } })
    if (running < 0) list.push({ x: RUN_START[0], z: RUN_START[1], reach: 1.8, prompt: 'start the run', act() { running = 0; runClock = 0; sound.pad(4) } })
    if (!drop) {
      list.push({
        x: PICKUP[0], z: PICKUP[1], reach: 1.9, prompt: 'take a box',
        act() {
          drop = nextDrop(last, Math.random)
          shipClock = 0
          hero.carry(true)
          beam.position.set(drop.x, floor(drop.x, drop.z) + 0.03, drop.z)
          beam.visible = true
          sound.thud()
        },
      })
    } else {
      list.push({
        x: drop.x, z: drop.z, reach: 1.7, prompt: 'put it down',
        act() {
          if (!drop) return
          last = drop.to
          drop = null
          hero.carry(false)
          delivered++
          // Brisk legs are worth a little more.
          award(shipClock < 25 ? 8 : 5)
          sound.win()
          if (delivered >= 3) done('ship')
        },
      })
    }
    for (const b of beds) {
      if (b.state === 'growing' || b.state === 'flower') continue
      list.push({
        x: b.x, z: b.z, reach: 2.1, prompt: b.state === 'bare' ? 'plant something' : 'water it',
        act() {
          if (b.state === 'growing' || b.state === 'flower') return
          b.state = tend(b.state)
          b.clock = 0
          sound.thud()
        },
      })
    }
    return list
  }

  return {
    spots,
    ball: () => ({ ...ball, restart }),
    sitting: () => sitting,
    stand() { sitting = false },
    /** Where the job is, if there is one. */
    target: (): [number, number] | null => (running >= 0 ? RINGS[running] : drop ? [drop.x, drop.z] : null),
    /** One line on what is going on, or nothing. */
    job(): string {
      if (running >= 0) return `ring ${running + 1} of ${RINGS.length} · ${runClock.toFixed(1)}s`
      if (jam) return jamMode === 'show' ? `round ${jam.round + 1} · listen` : `round ${jam.round + 1} · your turn, ${jamNotes(jam).length - jam.at} to go`
      if (drop) return `box for ${byId[drop.to].sign} · ${Math.floor(shipClock)}s`
      return ''
    },
    /** Puts down whatever is in hand. For when the wardens win. */
    dropEverything() {
      drop = null
      running = -1
      runClock = 0
      shipClock = 0
      jam = null
      jamMode = 'show'
      jamClock = 0
      shown = 0
      sitting = false
      beam.visible = false
      rings.forEach(({ ring }) => { ring.visible = false })
      hero.carry(false)
    },
    /** Everything back to how it was, for going round again. */
    reset() {
      this.dropEverything()
      taken.clear()
      delivered = 0
      restart = 0
      stuck = 0
      last = null
      best = Infinity
      under = -1
      beds.forEach((b) => { b.state = 'bare'; b.clock = 0; b.plant.visible = false })
      pads.forEach((p) => { p.glow = 0; p.material.emissiveIntensity = 0.25 })
      Object.assign(ball, { x: BALL_START[0], z: BALL_START[1], vx: 0, vz: 0 })
    },
    tick(dt: number, clock: number, px: number, pz: number, speed: number, playing: boolean) {
      if (disposed || !Number.isFinite(dt) || dt < 0 || !Number.isFinite(clock) || !Number.isFinite(px) || !Number.isFinite(pz) || !Number.isFinite(speed)) return
      const here = platformAt(px, pz)?.id ?? null

      SPARKS.forEach(([x, z], i) => {
        if (playing && !taken.has(i) && Math.hypot(px - x, pz - z) < 0.95) {
          taken.add(i)
          award(1)
          sound.spark()
        }
        const s = taken.has(i) ? 0 : 1
        m.compose(new THREE.Vector3(x, floor(x, z) + 0.75 + Math.sin(clock * 2 + i) * 0.1, z), q.setFromAxisAngle(up, clock * 1.8 + i), new THREE.Vector3(s, s, s))
        sparks.setMatrixAt(i, m)
      })
      sparks.instanceMatrix.needsUpdate = true

      // The tune.
      const on = PADS.findIndex(([x, z]) => Math.hypot(px - x, pz - z) < PAD_RADIUS)
      if (jam && here !== 'jam') jam = null
      if (jam && jamMode === 'show') {
        jamClock += dt
        const notes = jamNotes(jam)
        while (shown < notes.length && jamClock > shown * 0.62) light(notes[shown++])
        if (shown >= notes.length && jamClock > notes.length * 0.62 + 0.25) jamMode = 'play'
      }
      if (playing && on >= 0 && on !== under) {
        if (jam && jamMode === 'play') {
          const step = pressPad(jam, on)
          jam = step.jam
          if (step.result === 'wrong') { sound.wrong(); showTune(1.1) } else light(on)
          if (step.result === 'round') showTune(1.2)
          if (step.result === 'won') { jam = null; award(10); done('jam'); sound.win() }
        } else if (!jam) light(on)
      }
      under = on
      for (const p of pads) {
        p.glow = Math.max(0, p.glow - dt * 2.2)
        p.material.emissiveIntensity = 0.25 + p.glow * 3.2
      }

      for (const b of beds) {
        if (b.state === 'growing') {
          b.clock += dt
          if (b.clock >= GROW_SECONDS) {
            b.state = 'flower'
            award(2)
            sound.spark()
            if (beds.every((o) => o.state === 'flower')) { done('grow'); sound.win() }
          }
        }
        b.plant.visible = b.state !== 'bare'
        const size = b.state === 'dry' ? 0.16 : b.state === 'growing' ? 0.16 + 0.84 * (b.clock / GROW_SECONDS) ** 1.6 : 1
        b.plant.scale.setScalar(size)
        b.plant.rotation.z = Math.sin(clock * 1.3 + b.x) * 0.05
      }

      // The match. The keeper is out in game.ts with everyone else who has legs.
      if (restart > 0) {
        restart -= dt
        if (restart <= 0) Object.assign(ball, { x: BALL_START[0], z: BALL_START[1], vx: 0, vz: 0 })
      } else {
        if (playing && kick(ball, px, pz, 0.5, 4 + speed * 1.5)) sound.thud()
        if (kick(ball, PITCH.line - 1, keeperAt(clock), 0.55, 7)) sound.thud()
        stuck = stranded(ball) ? stuck + dt : 0
        if (stuck > 1.6) restart = 0.01
        if (roll(ball, dt)) {
          restart = 1.4
          ball.vx = ball.vz = 0
          award(3)
          done('goal')
          sound.win()
        }
      }
      ballMesh.position.set(ball.x, byId.play.y + BALL_RADIUS, ball.z)
      const pace = Math.hypot(ball.vx, ball.vz)
      if (pace > 0.02) ballMesh.quaternion.premultiply(q.setFromAxisAngle(spin.set(ball.vz / pace, 0, -ball.vx / pace), (pace * dt) / BALL_RADIUS))

      if (running >= 0) {
        runClock += dt
        const [x, z] = RINGS[running]
        if (Math.hypot(px - x, pz - z) < RING_REACH) {
          sound.spark()
          running++
          if (running === RINGS.length) {
            running = -1
            best = Math.min(best, runClock)
            const fast = runClock < RUN_PAR
            award(fast ? 12 : 4)
            sound.win()
            if (fast) done('run')
            say('the post', `${runClock.toFixed(1)} seconds. ${fast ? 'That is under forty. Nobody has gone that way round before!' : `Under ${RUN_PAR} counts. Hold shift!`} Best today: ${best.toFixed(1)}.`)
          }
        }
      }
      rings.forEach(({ ring, material }, i) => {
        const ahead = i - running
        ring.visible = running >= 0 && ahead >= 0 && ahead < 3
        const hot = ahead === 0 ? 2.4 + Math.sin(clock * 8) * 0.5 : 0.7
        material.color.setRGB(hot, hot * 0.55, hot * 0.12)
        material.opacity = ahead === 0 ? 1 : 0.4
      })

      beam.visible = drop !== null
      if (drop) shipClock += dt

      flames.forEach((f, i) => {
        f.scale.set(1 + Math.sin(clock * 9 + i * 2) * 0.12, 0.85 + Math.sin(clock * 13 + i * 1.7) * 0.2 + Math.sin(clock * 7.3 + i) * 0.12, 1)
        f.rotation.set(Math.sin(clock * 5 + i) * 0.09, clock * 0.6 + i, Math.cos(clock * 4.4 + i) * 0.09)
      })
    },
    dispose() {
      if (disposed) return
      this.dropEverything()
      disposed = true
      group.removeFromParent()
      sparks.dispose()
      for (const geo of new Set(ownedGeometries)) geo.dispose()
      for (const mat of new Set(ownedMaterials)) mat.dispose()
    },
  }
}

/** Where the keeper is along the goal line. Not quite wide enough, not quite fast enough. */
export const keeperAt = (clock: number) => byId.play.z + (Number.isFinite(clock) ? Math.sin(clock * 1.25) * 1.75 : 0)

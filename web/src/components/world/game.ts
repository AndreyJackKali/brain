import {
  BlendFunction, BloomEffect, EffectComposer, EffectPass, NoiseEffect, RenderPass, SMAAEffect, ToneMappingEffect, ToneMappingMode, VignetteEffect,
} from 'postprocessing'
import { N8AOPostPass } from 'n8ao'
import * as THREE from 'three'
import { EMPTY_PURSE, PITCH, pickHat, type HatId, type Purse, type TodoId } from './activities'
import { TOPICS, type TopicId } from './about'
import { blackHoodie, buildHero, buildTeeny, Crowd, type Carry, type Livery, type Look } from './bodies'
import { createBubbles } from './bubbles'
import { buildCage, CAGE_CENTRE } from './cage'
import { createCast } from './cast'
import { shiftAt, type DutyId } from './day'
import { createFun, keeperAt, lightShaft } from './fun'
import { createGuide } from './guide'
import { byId, groundAt, haulLoop, PATROLLED, platformAt, PLATFORMS, route, slide, strollLoop, type PlatformId } from './layout'
import { buildMaterials, sharedUniforms, WAVES } from './materials'
import { createSound } from './sound'
import { advice, awake, chatter, find, gateOpen, hunted, LINES, NAMES, START, TEARS, TEENY_THOUGHTS, thought, type Progress } from './story'
import { createTeeny, POLITE } from './teeny'
import { buildTerrain } from './terrain'
import type { Fonts } from './textures'

export type Phase = 'title' | 'dress' | 'play' | 'leaving' | 'out'

/** What the page shows over the canvas. */
export interface Hud {
  phase: Phase
  found: number
  /** What E would do right now. */
  prompt: string | null
  line: { who: string; text: string; key: number } | null
  place: string
  /** Bumps each time the wardens put me back, to flash the screen. */
  caught: number
  purse: Purse
  done: TodoId[]
  /** Whether the hat stall is open. */
  shop: boolean
  /** The question mark being read. */
  topic: TopicId | null
  /** The ones read so far. */
  seen: TopicId[]
  /** What Teeny is at. */
  duty: DutyId | null
  /** Whether Teeny is along for the walk, and near enough to ask. */
  teeny: { following: boolean; near: boolean }
}

export const FIRST_HUD: Hud = { phase: 'title', found: 0, prompt: null, line: null, place: '', caught: 0, purse: EMPTY_PURSE, done: [], shop: false, topic: null, seen: [], duty: null, teeny: { following: false, near: false } }

/** Page elements the frame loop writes to directly, so walking about doesn't re-render the page. */
export interface Overlay { bubbles: HTMLElement; job: HTMLElement; teeny: HTMLElement }

export interface World {
  /** From the title to the mirror, to pick a body. */
  mirror(): void
  begin(): void
  again(): void
  act(): void
  wake(): void
  hop(): void
  /** The touch stick, each axis -1 to 1. */
  stick(x: number, y: number): void
  dress(look: Look): void
  /** Buys, wears or takes off. */
  hat(id: HatId): void
  leaveShop(): void
  /** Opens a topic, from anywhere, or shuts it. */
  read(id: TopicId | null): void
  /** Asks Teeny along, or lets Teeny get back to work. */
  call(): void
  mute(on: boolean): void
  dispose(): void
}

const RADIUS = 0.5
const WALK = 4.6
const RUN = 8
const SPAWN: [number, number] = [0, 6.2]

interface Hauler { loop: [number, number][]; leg: number; x: number; z: number; yaw: number; speed: number; stare: number; phase: number }

type Outfit = { livery: Livery; carry: Carry }

const HAULERS: Outfit[] = (['amber', 'blue', 'pink', 'green', 'teal', 'purple', 'orange', 'sky', 'red', 'lime', 'amber', 'white', 'lilac', 'blue', 'green', 'pink'] as const)
  .map((livery, i) => ({ livery, carry: i % 4 === 3 ? 'tablet' : 'crate' }))

/** The ones past the loop, who go nowhere much and like it. */
const STROLLS: (Outfit & { between: [PlatformId, PlatformId] })[] = [
  { livery: 'lilac', carry: null, between: ['nap', 'jam'] },
  { livery: 'orange', carry: null, between: ['nap', 'jam'] },
  { livery: 'teal', carry: 'crate', between: ['jam', 'ship'] },
  { livery: 'amber', carry: 'crate', between: ['jam', 'ship'] },
  { livery: 'pink', carry: null, between: ['swap', 'play'] },
  { livery: 'white', carry: 'tablet', between: ['swap', 'play'] },
  { livery: 'lime', carry: null, between: ['run', 'grow'] },
  { livery: 'sky', carry: null, between: ['run', 'grow'] },
]

/** The ones with a spot of their own: where they stand and which way they face. */
const POSTED: (Outfit & { on: PlatformId; x: number; z: number; yaw: number; dance?: boolean })[] = [
  { livery: 'blue', carry: null, on: 'template', x: 4.6, z: -4.2, yaw: Math.PI },
  { livery: 'sky', carry: 'tablet', on: 'template', x: -5.1, z: -4.6, yaw: 2.6 },
  { livery: 'purple', carry: 'tablet', on: 'plan', x: 4.6, z: -3.3, yaw: Math.PI },
  { livery: 'lilac', carry: null, on: 'plan', x: -5.2, z: -4, yaw: Math.PI },
  { livery: 'pink', carry: 'tablet', on: 'memory', x: 3.8, z: -4.3, yaw: Math.PI },
  { livery: 'amber', carry: null, on: 'act', x: 5, z: -4, yaw: Math.PI },
  { livery: 'red', carry: 'crate', on: 'act', x: -5.6, z: -4.1, yaw: 0.6 },
  { livery: 'green', carry: 'tablet', on: 'reflect', x: 5, z: -3.8, yaw: Math.PI },
  { livery: 'lime', carry: null, on: 'reflect', x: -3.8, z: 5.2, yaw: -1.2 },
  { livery: 'teal', carry: 'tablet', on: 'core', x: 5.6, z: -5.2, yaw: -0.8 },
  { livery: 'orange', carry: null, on: 'core', x: -6, z: 4.6, yaw: 2.2 },
  { livery: 'amber', carry: null, on: 'dock', x: -4, z: -3.6, yaw: Math.PI },
  { livery: 'teal', carry: null, on: 'swap', x: 3.5, z: -4.9, yaw: 0 },
  { livery: 'red', carry: null, on: 'swap', x: -3.6, z: 3.4, yaw: 1 },
  { livery: 'green', carry: null, on: 'grow', x: -2.5, z: -5.2, yaw: -1.2 },
  { livery: 'pink', carry: null, on: 'grow', x: 2.5, z: 6.3, yaw: -1.6 },
  { livery: 'white', carry: null, on: 'run', x: -4, z: -3.6, yaw: 0.4 },
  { livery: 'pink', carry: null, on: 'jam', x: -2, z: -6.5, yaw: 0.3, dance: true },
  { livery: 'lime', carry: null, on: 'jam', x: 3.6, z: -6.7, yaw: -0.4, dance: true },
  { livery: 'sky', carry: null, on: 'jam', x: -7, z: 3.4, yaw: 1.3, dance: true },
  { livery: 'orange', carry: null, on: 'jam', x: 6.9, z: 3.6, yaw: -1.3, dance: true },
  { livery: 'red', carry: null, on: 'jam', x: -6.9, z: -3.3, yaw: 1, dance: true },
  { livery: 'amber', carry: 'tablet', on: 'ship', x: -4, z: 3.5, yaw: 0 },
  { livery: 'blue', carry: null, on: 'nap', x: -2.8, z: 4.6, yaw: Math.PI },
  { livery: 'lilac', carry: null, on: 'nap', x: -4.6, z: 2.8, yaw: Math.PI / 2 },
  { livery: 'white', carry: null, on: 'nap', x: -2.6, z: 0.9, yaw: 0 },
  { livery: 'lime', carry: null, on: 'omen', x: 4.8, z: 0.4, yaw: -0.7 },
  { livery: 'sky', carry: 'tablet', on: 'studio', x: 3.8, z: -3.2, yaw: Math.PI },
  { livery: 'purple', carry: null, on: 'play', x: -5.6, z: 5.9, yaw: 2.4 },
  { livery: 'red', carry: null, on: 'play', x: 7.1, z: 0, yaw: -Math.PI / 2 },
]
/** Clockwise from straight ahead. */
const ARROWS = ['↑', '↗', '→', '↘', '↓', '↙', '←', '↖']
const KEEPER = POSTED.length - 1
const VALID_TOPICS = new Set<TopicId>(TOPICS.map((t) => t.id))

const placeName = (id: PlatformId) => (id === 'core' ? 'the core' : id === 'gate' ? 'the front door' : byId[id].sign.toLowerCase())

const turnTo = (from: number, to: number, most: number) => {
  const d = Math.atan2(Math.sin(to - from), Math.cos(to - from))
  return from + Math.max(-most, Math.min(most, d))
}

/** Resolves positive finite viewport dimensions, or null when the canvas has no visible area. */
export function safeViewportSize(
  clientWidth: number,
  clientHeight: number,
  innerWidth: number,
  innerHeight: number,
): [number, number] | null {
  const w = clientWidth || innerWidth
  const h = clientHeight || innerHeight
  if (!Number.isFinite(w) || !Number.isFinite(h) || w <= 0 || h <= 0) return null
  return [w, h]
}

/** Camera drag and zoom are only active during play when no overlay modal is open. */
export function canOrbitCamera(phase: Phase, shopping: boolean): boolean {
  return phase === 'play' && !shopping
}

/** Clamps a frame delta in seconds to [0, 0.05] and zeroes non-finite or backward timestamps. */
export function clampFrameDelta(now: number, last: number): number {
  if (!Number.isFinite(now) || !Number.isFinite(last)) return 0
  return Math.min(0.05, Math.max(0, (now - last) / 1000))
}

export function createWorld(canvas: HTMLCanvasElement, overlay: Overlay, fonts: Fonts, still: boolean, saved: { look: Look; purse: Purse; seen: TopicId[] }, onHud: (change: Partial<Hud>) => void): World {
  const coarse = window.matchMedia('(pointer: coarse)').matches
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', stencil: false })
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFShadowMap
  renderer.toneMapping = THREE.NoToneMapping
  renderer.info.autoReset = false
  const rawDpr = Number.isFinite(window.devicePixelRatio) && window.devicePixelRatio > 0 ? window.devicePixelRatio : 1
  let ratio = Math.min(rawDpr, coarse ? 1.25 : 1.5)

  const scene = new THREE.Scene()
  scene.background = new THREE.Color('#020308')
  scene.fog = new THREE.FogExp2('#050a16', 0.0125)
  const camera = new THREE.PerspectiveCamera(34, 1, 0.5, 2600)

  const shared = sharedUniforms()
  const materials = buildMaterials(shared)
  const terrain = buildTerrain(materials, shared, fonts)
  const cage = buildCage(shared)
  scene.add(terrain.group, cage.group)

  // A soft box of coloured panels to reflect: what makes the vinyl and metal read as real.
  const pmrem = new THREE.PMREMGenerator(renderer)
  const studio = new THREE.Scene()
  const panel = (color: string, gain: number, x: number, y: number, z: number, s: number) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(s, s), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(gain), side: THREE.DoubleSide }))
    m.position.set(x, y, z)
    m.lookAt(0, 0, 0)
    studio.add(m)
  }
  studio.background = new THREE.Color('#0c1220')
  panel('#bcd4ff', 7, 2, 9, 3, 6)
  panel('#2f8cff', 5, -9, 2, -3, 6)
  panel('#ffb066', 4, 9, 1, 4, 5)
  panel('#7dffb0', 1.6, 0, -9, 0, 8)
  const env = pmrem.fromScene(studio, 0.03)
  studio.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return
    o.geometry.dispose()
    for (const m of [o.material].flat() as THREE.Material[]) m.dispose()
  })
  scene.environment = env.texture
  scene.environmentIntensity = 0.42

  const moon = new THREE.DirectionalLight('#c5d8ff', 2.3)
  moon.castShadow = true
  const mapSize = coarse ? 1536 : 3072
  moon.shadow.mapSize.set(mapSize, mapSize)
  moon.shadow.camera.left = moon.shadow.camera.bottom = -26
  moon.shadow.camera.right = moon.shadow.camera.top = 26
  moon.shadow.camera.near = 10
  moon.shadow.camera.far = 150
  moon.shadow.bias = -0.0004
  moon.shadow.normalBias = 0.035
  moon.shadow.radius = 3
  scene.add(moon, moon.target, new THREE.HemisphereLight('#4a6aa8', '#2a1c18', 0.75))

  const lamp = (color: string, power: number, reach: number, x: number, y: number, z: number) => {
    const l = new THREE.PointLight(color, power, reach, 1.7)
    l.position.set(x, y, z)
    scene.add(l)
    return l
  }
  const heartLight = lamp('#2f9dff', 95, 22, 0, 2.8, 0)
  // Every terrace has a lamp in its colour, but only the nearest few are lit: lights are what cost.
  const lamps = [
    ...PLATFORMS.filter((p) => p.walls && p.id !== 'gate').map((p) => ({ color: p.color, power: p.id === 'home' ? 34 : 60, reach: 17, x: p.x - p.w * 0.14, y: p.y + (p.id === 'home' ? 4.4 : 3), z: p.z - p.d * 0.22 })),
    { color: '#ffb45a', power: 26, reach: 11, x: -18.8, y: 2.4, z: 3 },
    { color: '#ffb45a', power: 26, reach: 11, x: 7.2, y: 0.4, z: 29 },
    { color: '#ff7a2a', power: 55, reach: 14, x: byId.nap.x - 2.8, y: byId.nap.y + 1.5, z: byId.nap.z + 2.8 },
    // The house: the front room, the bathroom, the office.
    { color: '#ffbe78', power: 40, reach: 16, x: byId.home.x + 4, y: 4.6, z: byId.home.z + 6 },
    { color: '#a8e4ff', power: 34, reach: 11, x: byId.home.x - 7, y: 3, z: byId.home.z + 5.5 },
    { color: '#7fb4ff', power: 38, reach: 12, x: byId.home.x + 7, y: 3, z: byId.home.z - 6.5 },
    { color: '#9a7dff', power: 40, reach: 11, x: byId.omen.x + 2.9, y: byId.omen.y + 2.2, z: byId.omen.z + 2.9 },
    { color: '#ffe0a0', power: 30, reach: 11, x: byId.swap.x + 3.4, y: byId.swap.y + 3, z: byId.swap.z - 1.5 },
  ]
  const lit = Array.from({ length: coarse ? 5 : 8 }, () => lamp('#fff', 0, 17, 0, -50, 0))
  const lightNear = (x: number, z: number, all: boolean) => {
    const order = lamps.map((l) => ({ l, d: Math.hypot(l.x - x, l.z - z) })).sort((a, b) => a.d - b.d)
    lit.forEach((light, i) => {
      const { l, d } = order[i]
      light.position.set(l.x, l.y, l.z)
      light.color.set(l.color)
      light.distance = l.reach
      // Gone before it can be swapped for another, so nothing pops.
      light.intensity = l.power * (all ? 1 : THREE.MathUtils.clamp((order[lit.length].d - d) / 7, 0, 1))
    })
  }
  const gateLight = lamp('#eaf4ff', 0, 40, 0, 6.5, byId.gate.z - 3)
  // Follows me about, so I always read against the stone.
  const mine = lamp('#ffe2a8', 13, 7.5, 0, 3, 0)

  const hero = buildHero(materials)
  let purse = saved.purse
  let look_ = saved.look
  hero.dress(look_, purse.wearing)
  const teeny = buildTeeny(materials, undefined, blackHoodie(fonts.display))
  // Everyone looks alike, so a faint ring on the floor says which one is you.
  const halo = new THREE.Mesh(
    new THREE.RingGeometry(0.62, 0.7, 48).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.5, depthWrite: false }),
  )
  scene.add(hero.root, hero.drawn, teeny.root, halo)
  // The spares. They have my face.
  terrain.pods.forEach((at, i) => {
    const spare = buildTeeny(materials, '#d8b75a')
    spare.root.position.copy(at)
    spare.root.scale.setScalar(0.94)
    spare.root.rotation.y = [0.2, -0.3, 0.1, 0.6][i % 4]
    spare.pose(3.62 + i * 37, 0, 0, 'happy')
    scene.add(spare.root)
  })

  const crowd = new Crowd([...HAULERS, ...STROLLS, ...POSTED, { livery: 'warden', carry: null }, { livery: 'warden', carry: null }], materials)
  scene.add(crowd.group)
  const loops = [...HAULERS.map((_, i) => haulLoop(i % 2 === 1)), ...STROLLS.map((w) => strollLoop(...w.between))]
  const haulers: Hauler[] = loops.map((loop, i) => {
    const leg = i % loop.length
    const [ax, az] = loop[leg]
    const [bx, bz] = loop[(leg + 1) % loop.length]
    const s = ((i * 0.37) % 0.8) + 0.1
    return { loop, leg, x: ax + (bx - ax) * s, z: az + (bz - az) * s, yaw: 0, speed: 0, stare: 0, phase: i * 1.7 }
  })
  const guards = [-1, 1].map((s) => ({ x: byId.warden.x + s * 1.3, z: byId.warden.z + 1, yaw: 0.8, speed: 0, home: [byId.warden.x + s * 1.3, byId.warden.z + 1] as const }))

  // A tear is a splinter of the world with the code showing through, under a thin shaft of light.
  const splinter = new THREE.OctahedronGeometry(0.34, 0).scale(0.6, 1.5, 0.6)
  const tears = TEARS.map((t) => {
    const p = byId[t.on]
    const group = new THREE.Group()
    group.position.set(p.x + t.x, p.y, p.z + t.z)
    const hot = new THREE.Mesh(splinter, new THREE.MeshBasicMaterial({ color: new THREE.Color(0.35, 2.6, 1) }))
    const wire = new THREE.Mesh(splinter, new THREE.MeshBasicMaterial({ color: new THREE.Color(0.3, 1.8, 0.8), wireframe: true }))
    wire.scale.setScalar(1.7)
    const shaft = lightShaft([0.05, 0.5, 0.2])
    group.add(hot, wire, shaft)
    scene.add(group)
    return { ...t, group, hot, wire, at: new THREE.Vector3(p.x + t.x, p.y, p.z + t.z) }
  })

  // Motes: dust in the lamplight, and a little code coming off the void.
  const motes = new Float32Array(1500 * 3)
  for (let i = 0; i < 1500; i++) motes.set([(Math.random() - 0.5) * 140, Math.random() * 22 - 8, (Math.random() - 0.5) * 120 + 4], i * 3)
  const dustGeometry = new THREE.BufferGeometry()
  dustGeometry.setAttribute('position', new THREE.BufferAttribute(motes, 3))
  const dustDpr = { value: ratio }
  const dust = new THREE.Points(dustGeometry, new THREE.ShaderMaterial({
    uniforms: { ...shared, uDpr: dustDpr }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `uniform float uTime; uniform float uDpr; varying float vA; void main(){ vec3 p=position; float k=fract(p.x*7.13); p.y=mod(p.y+8.0+uTime*(0.12+k*0.3),22.0)-8.0; p.x+=sin(uTime*0.3+k*40.0)*0.8; vec4 mv=modelViewMatrix*vec4(p,1.0); vA=smoothstep(60.0,12.0,-mv.z)*(0.35+0.65*k); gl_PointSize=uDpr*(1.0+k*1.6)*24.0/-mv.z; gl_Position=projectionMatrix*mv; }`,
    fragmentShader: `uniform float uAwake; varying float vA; void main(){ float d=length(gl_PointCoord-0.5); gl_FragColor=vec4(mix(vec3(0.5,0.75,1.0),vec3(0.3,1.0,0.5),uAwake)*smoothstep(0.5,0.1,d)*vA*0.7,1.0); }`,
  }))
  dust.frustumCulled = false
  scene.add(dust)

  // --- the lens
  const composer = new EffectComposer(renderer, { frameBufferType: THREE.HalfFloatType, multisampling: 0 })
  composer.addPass(new RenderPass(scene, camera))
  const ao = new N8AOPostPass(scene, camera, 1, 1)
  ao.configuration.aoRadius = 1.6
  ao.configuration.distanceFalloff = 0.6
  ao.configuration.intensity = 3.2
  ao.configuration.color = new THREE.Color('#05030a')
  ao.configuration.gammaCorrection = false
  ao.setQualityMode(coarse ? 'Performance' : 'Medium')
  composer.addPass(ao)
  const bloom = new BloomEffect({ mipmapBlur: true, intensity: 0.85, luminanceThreshold: 0.95, luminanceSmoothing: 0.25, radius: 0.72 })
  const grain = new NoiseEffect({ blendFunction: BlendFunction.OVERLAY, premultiply: false })
  grain.blendMode.opacity.value = 0.05
  composer.addPass(new EffectPass(camera, bloom, new ToneMappingEffect({ mode: ToneMappingMode.ACES_FILMIC }), new VignetteEffect({ offset: 0.28, darkness: 0.62 }), grain))
  composer.addPass(new EffectPass(camera, new SMAAEffect()))

  let disposed = false
  const resize = () => {
    if (disposed) return
    const size = safeViewportSize(canvas.clientWidth, canvas.clientHeight, window.innerWidth, window.innerHeight)
    if (!size) return
    const [w, h] = size
    dustDpr.value = ratio
    renderer.setPixelRatio(ratio)
    composer.setSize(w, h, false)
    camera.aspect = w / h
    // Tall screens see less to the sides, so open the lens a little.
    camera.fov = w < h ? 46 : 34
    camera.updateProjectionMatrix()
  }
  resize()
  const watcher = new ResizeObserver(resize)
  watcher.observe(canvas)

  // --- state
  let phase: Phase = 'title'
  let progress: Progress = START
  let [px, pz] = SPAWN
  let py = 0
  let lift = 0
  let rise = 0
  let yaw = 0
  let speed = 0
  let shock = 0
  let waveNext = 0
  let waveReady = 0
  let lineKey = 0
  let caught = 0
  let door = 0
  let wakeful = 0
  let leaving = 0
  let clock = 0
  let prompt: string | null = null
  let place = ''
  const mind = createTeeny({ body: teeny, fonts })
  // On the front page I wait by the way in. Work starts when you do.
  mind.greet(Infinity)
  const mate = mind.me
  let duty: DutyId | null = null
  let close = false
  let talks = 0
  let thinkAt = 2
  let done: TodoId[] = []
  /** Something is open over the world: the hat stall, or a page about me. */
  let shopOpen = false
  let openTopic: TopicId | null = null
  const isModalOpen = () => shopOpen || openTopic !== null
  let view = { yaw: 0.72, pitch: 0.62, far: 17 }
  const want = { ...view }
  const stick = { x: 0, y: 0 }
  let drag: { id: number; x: number; y: number } | null = null
  const keys = new Set<string>()
  const timers = new Set<number>()
  const clearTimers = () => {
    timers.forEach((id) => window.clearTimeout(id))
    timers.clear()
  }
  const focus = new THREE.Vector3(px, 1, pz)
  const from = new THREE.Vector3()
  const look = new THREE.Vector3()

  const say = (who: string, text: string) => onHud({ line: { who, text, key: ++lineKey } })
  const wave = (x: number, y: number, z: number, strength = 1) => {
    shared.uWave.value[waveNext].set(x, y, z, 0)
    shared.uWaveFade.value[waveNext] = strength
    waveNext = (waveNext + 1) % WAVES
  }

  const sound = createSound()
  const bubbles = createBubbles(overlay.bubbles, camera, coarse ? 3 : 5)
  const finish = (id: TodoId) => {
    if (done.includes(id)) return
    done = [...done, id]
    onHud({ done })
  }
  const award = (n: number) => {
    purse = { ...purse, sparks: purse.sparks + n }
    onHud({ purse })
  }
  const nearTeeny = (d: number) => Math.hypot(mate.x - px, mate.z - pz) < d
  const read = (id: TopicId | null) => {
    if (disposed) return
    const nextTopic = id !== null && VALID_TOPICS.has(id) ? id : null
    if (id !== null && nextTopic === null) return
    if (nextTopic) {
      const seen = guide.see(nextTopic)
      if (seen.length === TOPICS.length) finish('learn')
      onHud({ seen })
    }
    openTopic = nextTopic
    if (isModalOpen()) {
      drag = null
      stick.x = stick.y = 0
    }
    keys.clear()
    onHud({ topic: nextTopic })
  }
  const guide = createGuide({ scene, fonts, open(id) { sound.spark(); read(id) } })
  guide.load(saved.seen)
  const company = () => onHud({ teeny: { following: mind.following(), near: close } })
  const along = (on: boolean) => {
    mind.follow(on)
    company()
  }
  const call = () => {
    if (disposed || phase !== 'play' || isModalOpen() || gateOpen(progress) || !(mind.following() || nearTeeny(4))) return
    finish('meet')
    along(!mind.following())
    say('teeny', mind.following() ? LINES.come : LINES.back)
  }
  const fun = createFun({
    scene, materials, hero, sound, say, award, done: finish,
    withTeeny: () => nearTeeny(12),
    shop() { if (disposed) return; shopOpen = true; drag = null; stick.x = stick.y = 0; keys.clear(); onHud({ shop: true }) },
  })

  const cast = createCast({
    scene, materials, font: fonts.display, sound, say, done: finish,
    withTeeny: () => nearTeeny(12),
  })

  const near = () => {
    const tear = tears.find((t) => !progress.found.includes(t.id) && Math.hypot(t.at.x - px, t.at.z - pz) < 2.3)
    if (tear) return { kind: 'tear' as const, tear, prompt: tear.name }
    if (!gateOpen(progress) && Math.hypot(px - byId.gate.x, pz - (byId.gate.z - 4)) < 3.4) return { kind: 'gate' as const, prompt: 'try the door' }
    const spot = [...guide.spots(), ...fun.spots(), ...cast.spots(progress.found)].filter((s) => Math.hypot(s.x - px, s.z - pz) < s.reach).sort((a, b) => Math.hypot(a.x - px, a.z - pz) - Math.hypot(b.x - px, b.z - pz))[0]
    if (spot) return { kind: 'spot' as const, spot, prompt: spot.prompt }
    if (!mind.following() && nearTeeny(POLITE)) return { kind: 'teeny' as const, prompt: mind.working() ? 'ask teeny about this' : 'talk to teeny' }
    let best = -1
    let dist = 1.9
    crowd.workers.forEach((w, i) => {
      if (w.livery === 'warden') return
      const d = Math.hypot(w.root.position.x - px, w.root.position.z - pz)
      if (d < dist) { dist = d; best = i }
    })
    if (best >= 0) return { kind: 'worker' as const, index: best, prompt: `talk to ${NAMES[best % NAMES.length]}` }
    return nearTeeny(2.4) ? { kind: 'teeny' as const, prompt: 'talk to teeny' } : null
  }

  const act = () => {
    if (disposed || phase !== 'play' || isModalOpen()) return
    const n = near()
    if (!n) return
    if (n.kind === 'gate') return say('teeny', LINES.gateShut)
    if (n.kind === 'spot') return n.spot.act()
    if (n.kind === 'teeny') {
      if (!done.includes('meet')) {
        finish('meet')
        return say('teeny', LINES.meet)
      }
      // At work it's work first, then whatever else is on my mind.
      const { say: lines } = mind.shift().duty
      const n = talks++
      return say('teeny', mind.working() && n % 2 === 0 ? lines[(n / 2) % lines.length] : advice(progress.found, n))
    }
    if (n.kind === 'worker') {
      if (n.index < haulers.length) haulers[n.index].stare = 3.4
      return say(NAMES[n.index % NAMES.length], chatter(progress.found.length, n.index * 3 + clock))
    }
    const before = progress
    progress = find(progress, n.tear.id)
    if (progress === before) return
    sound.tear()
    if (gateOpen(progress)) {
      finish('tears')
      along(true)
    }
    wave(n.tear.at.x, n.tear.at.y + 1, n.tear.at.z, 1)
    shock = 1.5
    haulers.forEach((h) => { h.stare = Math.max(h.stare, 2 + Math.random()) })
    onHud({ found: progress.found.length })
    say('teeny', n.tear.line)
    if (n.tear.id === 'board') terrain.say([['Who is writing', '#8dffb0'], ['this?', '#8dffb0'], ['> teeny', '#ffd23d']])
    const timer = window.setTimeout(() => {
      timers.delete(timer)
      if (disposed || phase !== 'play') return
      if (gateOpen(progress)) say('teeny', LINES.open)
      else if (hunted(progress) && !hunted(before)) say('teeny', LINES.hunted)
    }, 6500)
    timers.add(timer)
  }

  const wake = () => {
    if (disposed || phase !== 'play' || isModalOpen() || clock < waveReady) return
    waveReady = clock + 2.4
    wave(px, py + 0.8, pz, 1)
  }
  const hop = () => { if (!disposed && phase === 'play' && !isModalOpen() && !fun.sitting() && lift === 0) rise = 6.4 }

  const reset = () => {
    ;[px, pz] = SPAWN
    py = lift = rise = speed = 0
    yaw = 0
    fun.dropEverything()
    if (mind.following()) mind.fetch()
    guards.forEach((g) => { [g.x, g.z] = g.home })
  }

  const mirror = () => {
    if (disposed) return
    phase = 'dress'
    sound.start()
    onHud({ phase })
  }
  const begin = () => {
    if (disposed) return
    sound.start()
    onHud({ purse })
    phase = 'play'
    Object.assign(want, { yaw: 0.72, pitch: 0.62, far: 17 })
    onHud({ phase })
    mind.greet(11)
    company()
    say('teeny', LINES.start)
  }
  const again = () => {
    if (disposed) return
    clearTimers()
    shopOpen = false
    openTopic = null
    drag = null
    stick.x = stick.y = 0
    keys.clear()
    progress = START
    leaving = 0
    talks = 0
    done = []
    fun.reset()
    cast.reset()
    cage.outside(false)
    if (scene.fog) (scene.fog as THREE.FogExp2).density = 0.0125
    terrain.say([['What worked?', '#8dffb0'], ['What failed?', '#ffb45a'], ['Improve strategy', '#e8fff0']])
    reset()
    focus.set(px, 1, pz)
    view = { ...want }
    onHud({ found: 0, done, shop: false, topic: null })
    begin()
  }

  // --- hands
  const typing = (e: KeyboardEvent) => e.metaKey || e.ctrlKey || e.altKey
  const down = (e: KeyboardEvent) => {
    if (disposed || typing(e) || phase !== 'play' || isModalOpen()) return
    // A focused button keeps its own space and enter.
    if (e.target instanceof HTMLElement && e.target.closest('a,button') && (e.code === 'Space' || e.code === 'Enter')) return
    if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Space'].includes(e.code)) e.preventDefault()
    keys.add(e.code)
    if (e.repeat) return
    if (e.code === 'KeyE' || e.code === 'Enter') act()
    if (e.code === 'KeyQ') wake()
    if (e.code === 'KeyF') call()
    if (e.code === 'Space') hop()
  }
  const up = (e: KeyboardEvent) => keys.delete(e.code)
  const blur = () => keys.clear()
  const grab = (e: PointerEvent) => {
    if (disposed || !canOrbitCamera(phase, isModalOpen()) || drag !== null) return
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY }
    try {
      canvas.setPointerCapture(e.pointerId)
    } catch {
      // Ignore synthetic or ended pointers.
    }
  }
  const pull = (e: PointerEvent) => {
    if (disposed || !drag || drag.id !== e.pointerId) return
    if (!Number.isFinite(e.clientX) || !Number.isFinite(e.clientY)) return
    want.yaw -= (e.clientX - drag.x) * 0.005
    want.pitch = Math.min(1.2, Math.max(0.16, want.pitch + (e.clientY - drag.y) * 0.004))
    drag.x = e.clientX
    drag.y = e.clientY
  }
  const drop = (e: PointerEvent) => {
    if (!drag || drag.id !== e.pointerId) return
    drag = null
    try {
      canvas.releasePointerCapture?.(e.pointerId)
    } catch {
      // Ignore if pointer capture was already released.
    }
  }
  const zoom = (e: WheelEvent) => {
    if (disposed || !canOrbitCamera(phase, isModalOpen())) return
    if (!Number.isFinite(e.deltaY)) return
    e.preventDefault()
    const clampedExp = Math.min(2, Math.max(-2, e.deltaY * 0.001))
    want.far = Math.min(34, Math.max(7, want.far * Math.exp(clampedExp)))
  }
  window.addEventListener('keydown', down)
  window.addEventListener('keyup', up)
  window.addEventListener('blur', blur)
  canvas.addEventListener('pointerdown', grab)
  canvas.addEventListener('pointermove', pull)
  canvas.addEventListener('pointerup', drop)
  canvas.addEventListener('pointercancel', drop)
  canvas.addEventListener('wheel', zoom, { passive: false })

  // --- the loop
  const movePlayer = (dt: number) => {
    let ix = stick.x
    let iz = stick.y
    if (keys.has('KeyW') || keys.has('ArrowUp')) iz -= 1
    if (keys.has('KeyS') || keys.has('ArrowDown')) iz += 1
    if (keys.has('KeyA') || keys.has('ArrowLeft')) ix -= 1
    if (keys.has('KeyD') || keys.has('ArrowRight')) ix += 1
    if (isModalOpen()) ix = iz = 0
    const push = Math.min(1, Math.hypot(ix, iz))
    if (push > 0.05) fun.stand()
    const run = keys.has('ShiftLeft') || keys.has('ShiftRight') || Math.hypot(stick.x, stick.y) > 0.92
    speed += ((push > 0.05 ? push * (run ? RUN : WALK) : 0) - speed) * Math.min(1, dt * 11)
    if (push > 0.05) {
      const a = Math.atan2(ix, iz) + view.yaw
      yaw = turnTo(yaw, a, dt * 12)
      ;[px, pz] = slide(px, pz, Math.sin(a) * speed * dt, Math.cos(a) * speed * dt, RADIUS, gateOpen(progress))
    }
    for (const root of [...crowd.workers.map((w) => w.root), ...cast.solid]) {
      const dx = px - root.position.x
      const dz = pz - root.position.z
      const d = Math.hypot(dx, dz)
      if (d > 0.01 && d < 0.95) [px, pz] = slide(px, pz, (dx / d) * (0.95 - d), (dz / d) * (0.95 - d), RADIUS, gateOpen(progress))
    }
    const ground = groundAt(px, pz) ?? py
    py += (ground - py) * Math.min(1, dt * 14)
    if (rise !== 0 || lift > 0) {
      lift += rise * dt
      rise -= 19 * dt
      if (lift <= 0) lift = rise = 0
    }
    if (gateOpen(progress) && pz < byId.gate.z - byId.gate.d / 2 + 1.1) {
      phase = 'leaving'
      leaving = 0
      finish('door')
      sound.win()
      bubbles.tick(0, false)
      keys.clear()
      cage.outside(true)
      onHud({ phase, prompt: null, line: null })
    }
  }

  const moveHaulers = (dt: number) => {
    haulers.forEach((h, i) => {
      const [tx, tz] = h.loop[(h.leg + 1) % h.loop.length]
      const dx = tx - h.x
      const dz = tz - h.z
      const d = Math.hypot(dx, dz)
      if (d < 0.15) h.leg = (h.leg + 1) % h.loop.length
      h.stare = Math.max(0, h.stare - dt)
      const ahead = (x: number, z: number, r: number) => {
        const ox = x - h.x
        const oz = z - h.z
        return Math.hypot(ox, oz) < r && ox * dx + oz * dz > 0
      }
      const blocked = (phase === 'play' && ahead(px, pz, 1.35)) || (mate.speed > 1 && ahead(mate.x, mate.z, 1.2)) || haulers.some((o, k) => k !== i && ahead(o.x, o.z, 1.25) && (k < i || Math.hypot(o.x - h.x, o.z - h.z) > 0.7))
      const go = h.stare > 0 || blocked || gateOpen(progress) ? 0 : 1.9
      h.speed += (go - h.speed) * Math.min(1, dt * 7)
      if (d > 0.01) {
        h.x += (dx / d) * Math.min(d, h.speed * dt)
        h.z += (dz / d) * Math.min(d, h.speed * dt)
      }
      const toMe = Math.atan2(px - h.x, pz - h.z)
      h.yaw = turnTo(h.yaw, h.stare > 0 || gateOpen(progress) ? toMe : Math.atan2(dx, dz), dt * 6)
      const w = crowd.workers[i]
      w.root.position.set(h.x, groundAt(h.x, h.z) ?? 0, h.z)
      w.root.rotation.y = h.yaw
      w.pose(clock + h.phase, h.speed / 1.9, 0)
    })
    POSTED.forEach((s, i) => {
      const w = crowd.workers[haulers.length + i]
      const p = byId[s.on]
      const [x, z] = i === KEEPER ? [PITCH.line - 1, keeperAt(clock)] : [p.x + s.x, p.z + s.z]
      const dist = Math.hypot(px - x, pz - z)
      const turned = (dist < 3 && i !== KEEPER) || gateOpen(progress) ? Math.atan2(px - x, pz - z) : s.yaw
      w.root.position.set(x, p.y, z)
      w.root.rotation.y = turnTo(w.root.rotation.y, turned, dt * 5)
      w.pose(clock + (s.dance ? 0 : i * 2.3), i === KEEPER ? 0.8 : 0, s.dance ? 0 : Math.sin(clock * 0.6 + i * 2) * 0.12, { dance: s.dance ? 1 : 0 })
    })
  }

  const moveTeeny = (dt: number) => {
    mind.tick(dt, clock, px, pz, phase === 'play', shock > 0 ? 'shock' : hunted(progress) && mind.following() ? 'cross' : 'happy')
    if (phase === 'title') mate.yaw = 0.7
    if (mind.shift().id !== duty) onHud({ duty: (duty = mind.shift().id) })
    if (nearTeeny(4) !== close) {
      close = !close
      company()
    }
  }

  /** An arrow to a spot, as seen from where the camera stands, and how far it is. */
  const arrow = (x: number, z: number) => {
    const turn = Math.atan2(x - px, pz - z) + view.yaw
    return `${ARROWS[((Math.round(turn / (Math.PI / 4)) % 8) + 8) % 8]} ${Math.round(Math.hypot(x - px, z - pz))}`
  }

  /** Now and then somebody close by has a thought. */
  const think = () => {
    if (clock < thinkAt) return
    thinkAt = clock + 0.55 + Math.random() * 0.8
    const pick = Math.random() * 1000
    const { thoughts } = mind.shift().duty
    const mine = mind.working() && Math.random() < 0.8 ? thoughts : TEENY_THOUGHTS
    if (Math.random() < (nearTeeny(14) ? 0.3 : 0.05) && bubbles.think(teeny.root, mine[Math.floor(pick) % mine.length], 'teeny')) return
    const known = cast.everyone.filter((c) => Math.hypot(c.root.position.x - px, c.root.position.z - pz) < 15)
    const c = known[Math.floor(Math.random() * known.length)]
    if (c && Math.random() < 0.5 && bubbles.think(c.root, cast.think(c.id, pick), 'worker')) return
    const close = crowd.workers.filter((w) => w.livery !== 'warden' && Math.hypot(w.root.position.x - px, w.root.position.z - pz) < 17)
    const w = close[Math.floor(Math.random() * close.length)]
    if (w) bubbles.think(w.root, thought(platformAt(w.root.position.x, w.root.position.z)?.id ?? null, progress.found.length, pick), 'worker')
  }

  const moveGuards = (dt: number) => {
    const mineNow = platformAt(px, pz)?.id
    const chasing = phase === 'play' && !isModalOpen() && hunted(progress) && (!mineNow || PATROLLED.includes(mineNow)) && Math.abs(px) < 36 && pz < 36
    guards.forEach((g, i) => {
      let tx: number = g.home[0]
      let tz: number = g.home[1]
      if (chasing) {
        const mine_ = platformAt(px, pz)?.id
        const his = platformAt(g.x, g.z)?.id
        tx = px
        tz = pz
        if (mine_ && his && mine_ !== his) {
          const [, next] = route(his, mine_)
          const here = byId[his]
          const there = byId[next]
          // Line up with the bridge before crossing it.
          const off = there.z === here.z ? Math.abs(g.z - here.z) : Math.abs(g.x - here.x)
          ;[tx, tz] = off > 1.2 ? (there.z === here.z ? [g.x, here.z] : [here.x, g.z]) : [there.x, there.z]
        }
      }
      const dx = tx - g.x
      const dz = tz - g.z
      const d = Math.hypot(dx, dz)
      const pace = d < 0.2 ? 0 : chasing ? 3.1 + progress.found.length * 0.22 : 2
      g.speed += (pace - g.speed) * Math.min(1, dt * 4)
      if (d > 0.2) {
        const step = (g.speed * dt) / d
        const nudge = i ? 0.12 : -0.12
        ;[g.x, g.z] = slide(g.x, g.z, (dx - dz * nudge) * step, (dz + dx * nudge) * step, 0.45)
        g.yaw = turnTo(g.yaw, Math.atan2(dx, dz), dt * 5)
      } else g.yaw = turnTo(g.yaw, 0.8, dt * 3)
      const w = crowd.workers[crowd.workers.length - 2 + i]
      w.root.position.set(g.x, groundAt(g.x, g.z) ?? 0, g.z)
      w.root.rotation.y = g.yaw
      w.pose(clock + i, g.speed / 3.4, chasing ? 0 : Math.sin(clock * 0.5 + i) * 0.5)
      if (chasing && Math.hypot(px - g.x, pz - g.z) < 1.15 && lift < 0.7) {
        reset()
        focus.set(px, 1, pz)
        onHud({ caught: ++caught })
        sound.wrong()
        say('teeny', LINES.caught)
      }
    })
  }

  const ease = (t: number) => { const c = Math.min(1, Math.max(0, t)); return c * c * (3 - 2 * c) }

  const aim = (dt: number) => {
    if (phase === 'title') {
      const a = still ? 0.75 : 0.75 + Math.sin(clock * 0.07) * 0.35
      from.set(Math.sin(a) * 50, 29 + Math.sin(clock * 0.1) * (still ? 0 : 2), Math.cos(a) * 50)
      camera.position.copy(from)
      camera.lookAt(look.set(-4, -7, -4))
      return
    }
    if (phase === 'dress') {
      const k = still ? 1 : 1 - Math.exp(-dt * 3.2)
      const tall = camera.aspect < 1
      // Beside the panel on a wide screen, above it on a tall one.
      look.set(px + (tall ? 0 : 1.15), py + (tall ? -0.35 : 0.85), pz - (tall ? 0 : 0.63))
      from.set(px + Math.sin(0.5) * 6.6, py + 2.1, pz + Math.cos(0.5) * 6.6)
      camera.position.lerp(from, k)
      camera.lookAt(focus.lerp(look, k))
      return
    }
    if (phase === 'leaving' || phase === 'out') {
      leaving += dt
      // Out through the door, then back and back until the whole cage is one of many.
      const t = still ? 12 : leaving
      const k = ease(t / 11)
      const far = 16 + Math.pow(k, 2.2) * 720
      const a = 0.72 + k * 0.5
      const pitch = 0.5 - k * 0.06
      look.copy(focus).lerp(CAGE_CENTRE, ease(t / 5))
      camera.position.set(look.x + Math.sin(a) * Math.cos(pitch) * far, look.y + Math.sin(pitch) * far, look.z + Math.cos(a) * Math.cos(pitch) * far)
      // Aim low, so the cage sits above the words.
      look.y -= far * 0.13 * k
      camera.lookAt(look)
      ;(scene.fog as THREE.FogExp2).density = 0.0125 + (0.0011 - 0.0125) * ease(t / 6)
      if (t > 10.5 && phase !== 'out') {
        phase = 'out'
        onHud({ phase })
      }
      return
    }
    const s = Math.min(1, dt * 9)
    // By the fire the camera gets down too, and looks up at the bars.
    const goal = fun.sitting() ? { yaw: 0.9, pitch: -0.02, far: 9 } : want
    const ease_ = fun.sitting() ? Math.min(1, dt * 1.6) : s
    view.yaw += (goal.yaw - view.yaw) * ease_
    view.pitch += (goal.pitch - view.pitch) * ease_
    view.far += (goal.far - view.far) * Math.min(1, dt * 4)
    focus.lerp(look.set(px, py + 1.1, pz), Math.min(1, dt * 7))
    from.set(Math.sin(view.yaw) * Math.cos(view.pitch), Math.sin(view.pitch), Math.cos(view.yaw) * Math.cos(view.pitch)).multiplyScalar(view.far)
    camera.position.copy(focus).add(from)
    if (shock > 0 && !still) camera.position.x += Math.sin(clock * 60) * 0.05 * shock
    camera.position.y = Math.max(camera.position.y, py + 0.5)
    look.copy(focus)
    if (fun.sitting()) look.y += 1.6
    camera.lookAt(look)
  }

  const tick = (dt: number) => {
    clock += dt
    if (phase === 'play') movePlayer(dt)
    moveHaulers(dt)
    moveGuards(dt)
    shock = Math.max(0, shock - dt)

    hero.root.position.set(px, py + lift, pz)
    if (fun.sitting()) yaw = turnTo(yaw, Math.atan2(byId.nap.x - 2.8 - px, byId.nap.z + 2.8 - pz), dt * 6)
    hero.root.rotation.y = phase === 'title' ? 0.7 : phase === 'dress' ? 0.5 + Math.sin(clock * 0.8) * 0.45 : yaw
    hero.root.visible = phase !== 'leaving' && phase !== 'out'
    teeny.root.visible = hero.root.visible && phase !== 'dress'
    halo.visible = phase === 'play'
    halo.position.set(px, py + 0.06, pz)
    hero.pose(clock, phase === 'play' ? speed / WALK : 0, Math.min(1, lift), fun.sitting())
    moveTeeny(dt)
    cast.tick(dt, clock, px, pz, phase === 'play')
    fun.tick(dt, clock, px, pz, speed, phase === 'play' && !isModalOpen())
    guide.tick(clock, phase === 'play' ? view.yaw : 0.75)
    mine.position.set(px + Math.sin(view.yaw) * 1.8, py + 3, pz + Math.cos(view.yaw) * 1.8)

    wakeful += (awake(progress) - wakeful) * Math.min(1, dt * 0.9)
    shared.uTime.value = still ? clock * 0.25 : clock
    shared.uAwake.value = wakeful
    for (let i = 0; i < WAVES; i++) {
      const w = shared.uWave.value[i]
      if (w.w < 0) continue
      w.w += dt * 15
      shared.uWaveFade.value[i] = Math.max(0, 1 - Math.max(0, w.w - 24) / 14)
      if (w.w > 40) w.w = -1
    }
    heartLight.color.set('#2f9dff').lerp(new THREE.Color('#2fff86'), wakeful)
    door += ((gateOpen(progress) ? 1 : 0) - door) * Math.min(1, dt * 0.8)
    if (door < 0.002) door = 0
    terrain.door(door)
    gateLight.intensity = door * 420
    terrain.tick(clock, wakeful)

    tears.forEach((t, i) => {
      const gone = progress.found.includes(t.id)
      t.group.visible = !gone && phase !== 'out'
      t.hot.position.y = t.wire.position.y = 1.7 + Math.sin(clock * 1.6 + i) * 0.12
      t.hot.rotation.y = clock * 1.4
      t.wire.rotation.y = -clock
      const flick = Math.sin(clock * 23 + i * 5) > 0.93 ? 1.35 : 1
      t.hot.scale.set(flick, 1 / flick, flick)
    })

    crowd.sync()
    aim(dt)

    const centre = phase === 'title' ? look : focus
    // Snapped to the shadow map's own pixels, so edges don't crawl as it follows me.
    const texel = 52 / mapSize
    const reach = phase === 'title' || phase === 'leaving' || phase === 'out' ? 76 : 26
    if (moon.shadow.camera.right !== reach) {
      moon.shadow.camera.left = moon.shadow.camera.bottom = -reach
      moon.shadow.camera.right = moon.shadow.camera.top = reach
      moon.shadow.camera.updateProjectionMatrix()
    }
    moon.target.position.set(Math.round(centre.x / texel) * texel, 0, Math.round(centre.z / texel) * texel)
    moon.position.copy(moon.target.position).add(from.set(26, 48, 17))

    lightNear(centre.x, centre.z, phase !== 'play')
    if (phase === 'play') think()
    bubbles.tick(dt, phase === 'play' && !isModalOpen())

    if (phase === 'play') {
      let job = fun.job()
      const target = fun.target()
      if (target) job += ` ${arrow(target[0], target[1])}`
      if (overlay.job.textContent !== job) overlay.job.textContent = job
      const { doing, duty: { on: at } } = mind.shift()
      const busy = mind.following() ? 'teeny is with you' : mind.working() ? `teeny is ${doing}` : at === 'home' ? 'teeny is heading home' : `teeny is off to ${placeName(at)}`
      const where = nearTeeny(7) ? busy : `${busy} ${arrow(mate.x, mate.z)}`
      if (overlay.teeny.textContent !== where) overlay.teeny.textContent = where
      const p = near()?.prompt ?? null
      if (p !== prompt) onHud({ prompt: (prompt = p) })
      const on = platformAt(px, pz)
      const name = on ? placeName(on.id) : place
      if (name !== place) onHud({ place: (place = name) })
    }
  }

  let frame = 0
  let last = performance.now()
  let slow = 0
  let tier = 0
  const loop = (now: number) => {
    if (disposed) return
    frame = requestAnimationFrame(loop)
    const dt = clampFrameDelta(now, last)
    const rawTook = Number.isFinite(now) && Number.isFinite(last) ? (now - last) / 1000 : 0
    if (Number.isFinite(now)) last = now
    tick(dt)
    if (disposed) return
    renderer.info.reset()
    composer.render()
    // A machine that can't keep up gives away the expensive things first.
    if (!document.hidden && rawTook >= 0 && rawTook < 1) slow = slow * 0.97 + (rawTook > 0.03 ? 1 : 0) * 0.03
    if (slow > 0.72 && tier < 3) {
      tier++
      slow = 0
      if (tier === 1) ratio = Math.min(ratio, 1)
      if (tier === 2) ao.enabled = false
      if (tier === 3) ratio = 0.75
      resize()
    }
  }
  frame = requestAnimationFrame(loop)

  const world: World = {
    mirror, begin, again, act, wake, hop,
    stick(x, y) {
      if (disposed || isModalOpen() || !Number.isFinite(x) || !Number.isFinite(y)) {
        stick.x = 0
        stick.y = 0
        return
      }
      stick.x = Math.min(1, Math.max(-1, x))
      stick.y = Math.min(1, Math.max(-1, y))
    },
    dress(next) { if (disposed) return; look_ = next; hero.dress(look_, purse.wearing) },
    hat(id) {
      if (disposed) return
      const next = pickHat(purse, id)
      if (next === purse) return sound.wrong()
      purse = next
      hero.dress(look_, purse.wearing)
      if (purse.owned.length) finish('hat')
      sound.spark()
      onHud({ purse })
    },
    leaveShop() {
      if (disposed) return
      shopOpen = false
      onHud({ shop: false })
    },
    read,
    call,
    mute(on) { if (!disposed) sound.mute(on) },
    dispose() {
      if (disposed) return
      disposed = true
      clearTimers()
      bubbles.dispose()
      sound.close()
      cancelAnimationFrame(frame)
      watcher.disconnect()
      window.removeEventListener('keydown', down)
      window.removeEventListener('keyup', up)
      window.removeEventListener('blur', blur)
      canvas.removeEventListener('pointerdown', grab)
      canvas.removeEventListener('pointermove', pull)
      canvas.removeEventListener('pointerup', drop)
      canvas.removeEventListener('pointercancel', drop)
      canvas.removeEventListener('wheel', zoom)
      const trash = new Set<{ dispose(): void }>()
      scene.traverse((o) => {
        if (!(o instanceof THREE.Mesh || o instanceof THREE.Points)) return
        trash.add(o.geometry)
        for (const m of [o.material].flat() as THREE.Material[]) {
          trash.add(m)
          for (const v of Object.values(m)) if (v instanceof THREE.Texture) trash.add(v)
        }
      })
      trash.add(shared.uGlyphs.value)
      trash.forEach((t) => t.dispose())
      env.dispose()
      pmrem.dispose()
      composer.dispose()
      renderer.dispose()
    },
  }
  if (process.env.NODE_ENV !== 'production') {
    // For taking pictures and driving it from a script in development.
    Object.assign(window, {
      __world: {
        ...world,
        jump(x: number, z: number, v: Partial<typeof want> = {}) {
          px = x; pz = z; py = groundAt(x, z) ?? 0
          focus.set(x, py + 1.1, z)
          Object.assign(want, v)
          Object.assign(view, want)
        },
        step(seconds: number) { for (let s = 0; s < seconds; s += 0.033) tick(0.033) },
        at: () => ({ px, pz, phase, found: progress.found, tier, purse, done, job: fun.job(), sitting: fun.sitting(), ball: fun.ball(), mate: [mate.x, mate.z], shift: mind.shift().id, key: mind.shift().key, working: mind.working(), following: mind.following(), dog: cast.dog(), calls: renderer.info.render, guards: guards.map((g) => [g.x, g.z]) }),
        hold() { tier = 9 },
        /** Moves the clock on to the next time I'm at something. */
        when(id: DutyId) {
          let t = Date.now()
          while (shiftAt(t).id !== id) t += 10000
          Date.now = () => t
        },
        far() { return Math.hypot(px - mate.x, pz - mate.z) },
        face(a: number) { yaw = a },
      },
    })
  }
  return world
}

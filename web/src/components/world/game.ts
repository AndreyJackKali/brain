import {
  BlendFunction, BloomEffect, EffectComposer, EffectPass, NoiseEffect, RenderPass, SMAAEffect, ToneMappingEffect, ToneMappingMode, VignetteEffect,
} from 'postprocessing'
import { N8AOPostPass } from 'n8ao'
import * as THREE from 'three'
import { buildTeeny, Crowd, type Carry, type Livery } from './bodies'
import { buildCage, CAGE_CENTRE } from './cage'
import { byId, groundAt, haulLoop, platformAt, route, slide, type PlatformId } from './layout'
import { buildMaterials, sharedUniforms, WAVES } from './materials'
import { awake, chatter, find, gateOpen, hunted, LINES, START, TEARS, type Progress } from './story'
import { buildTerrain } from './terrain'
import type { Fonts } from './textures'

export type Phase = 'title' | 'play' | 'leaving' | 'out'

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
}

export const FIRST_HUD: Hud = { phase: 'title', found: 0, prompt: null, line: null, place: '', caught: 0 }

export interface World {
  begin(): void
  again(): void
  act(): void
  wake(): void
  hop(): void
  /** The touch stick, each axis -1 to 1. */
  stick(x: number, y: number): void
  dispose(): void
}

const RADIUS = 0.5
const WALK = 4.6
const RUN = 8
const SPAWN: [number, number] = [0, 6.2]

interface Hauler { loop: [number, number][]; leg: number; x: number; z: number; yaw: number; speed: number; stare: number; phase: number }

const HAULERS: { livery: Livery; carry: Carry }[] = Array.from({ length: 16 }, (_, i) => ({
  livery: (['amber', 'blue', 'amber', 'green', 'amber', 'purple', 'blue', 'amber'] as const)[i % 8],
  carry: i % 4 === 3 ? 'tablet' : 'crate',
}))

/** The ones with a desk: where they stand and which way they face. */
const POSTED: { livery: Livery; carry: Carry; on: PlatformId; x: number; z: number; yaw: number }[] = [
  { livery: 'blue', carry: null, on: 'template', x: 4.6, z: -4.2, yaw: Math.PI },
  { livery: 'blue', carry: 'tablet', on: 'template', x: -5.1, z: -4.6, yaw: 2.6 },
  { livery: 'purple', carry: 'tablet', on: 'plan', x: 4.6, z: -3.3, yaw: Math.PI },
  { livery: 'purple', carry: null, on: 'plan', x: -5.2, z: -4, yaw: Math.PI },
  { livery: 'purple', carry: 'tablet', on: 'memory', x: 3.8, z: -4.3, yaw: Math.PI },
  { livery: 'amber', carry: null, on: 'act', x: 5, z: -4, yaw: Math.PI },
  { livery: 'amber', carry: 'crate', on: 'act', x: -5.6, z: -4.1, yaw: 0.6 },
  { livery: 'green', carry: 'tablet', on: 'reflect', x: 5, z: -3.8, yaw: Math.PI },
  { livery: 'green', carry: null, on: 'reflect', x: -3.8, z: 5.2, yaw: -1.2 },
  { livery: 'green', carry: 'tablet', on: 'core', x: 5.6, z: -5.2, yaw: -0.8 },
  { livery: 'blue', carry: null, on: 'core', x: -6, z: 4.6, yaw: 2.2 },
  { livery: 'amber', carry: null, on: 'dock', x: -4, z: -3.6, yaw: Math.PI },
]

const turnTo = (from: number, to: number, most: number) => {
  const d = Math.atan2(Math.sin(to - from), Math.cos(to - from))
  return from + Math.max(-most, Math.min(most, d))
}

export function createWorld(canvas: HTMLCanvasElement, fonts: Fonts, still: boolean, onHud: (change: Partial<Hud>) => void): World {
  const coarse = window.matchMedia('(pointer: coarse)').matches
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', stencil: false })
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFShadowMap
  renderer.toneMapping = THREE.NoToneMapping
  renderer.info.autoReset = false
  let ratio = Math.min(window.devicePixelRatio, coarse ? 1.25 : 1.5)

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
  scene.environment = env.texture
  scene.environmentIntensity = 0.42

  const moon = new THREE.DirectionalLight('#c5d8ff', 2.3)
  moon.castShadow = true
  const mapSize = coarse ? 1536 : 3072
  moon.shadow.mapSize.set(mapSize, mapSize)
  moon.shadow.camera.left = moon.shadow.camera.bottom = -26
  moon.shadow.camera.right = moon.shadow.camera.top = 26
  moon.shadow.camera.near = 10
  moon.shadow.camera.far = 110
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
  for (const id of ['template', 'memory', 'plan', 'dock', 'act', 'pods', 'reflect', 'warden'] as const) {
    const p = byId[id]
    lamp(p.color, 60, 17, p.x - p.w * 0.14, p.y + 3, p.z - p.d * 0.22)
  }
  lamp('#ffb45a', 26, 11, -18.8, 2.4, 3)
  lamp('#ffb45a', 26, 11, 7.2, 0.4, 29)
  const gateLight = lamp('#eaf4ff', 0, 40, 0, 6.5, byId.gate.z - 3)
  // Follows me about, so I always read against the stone.
  const mine = lamp('#ffe2a8', 13, 7.5, 0, 3, 0)

  const teeny = buildTeeny(materials)
  scene.add(teeny.root)
  // The spares. They have my face.
  terrain.pods.forEach((at, i) => {
    const spare = buildTeeny(materials, '#d8b75a')
    spare.root.position.copy(at)
    spare.root.scale.setScalar(0.94)
    spare.root.rotation.y = [0.2, -0.3, 0.1, 0.6][i % 4]
    spare.pose(3.62 + i * 37, 0, 0, 'happy')
    scene.add(spare.root)
  })

  const crowd = new Crowd([...HAULERS, ...POSTED, { livery: 'warden', carry: null }, { livery: 'warden', carry: null }], materials)
  scene.add(crowd.group)
  const haulers: Hauler[] = HAULERS.map((_, i) => {
    const loop = haulLoop(i % 2 === 1)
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
    const shaft = new THREE.Mesh(
      new THREE.CylinderGeometry(0.2, 0.42, 12, 16, 1, true).translate(0, 6, 0),
      new THREE.ShaderMaterial({
        transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
        vertexShader: 'varying vec2 vUv; varying vec3 vN; varying vec3 vV; void main(){ vUv=uv; vN=normalMatrix*normal; vec4 mv=modelViewMatrix*vec4(position,1.0); vV=-mv.xyz; gl_Position=projectionMatrix*mv; }',
        // Bright through the middle and gone at the edges, so it reads as light and not a tube.
        fragmentShader: 'varying vec2 vUv; varying vec3 vN; varying vec3 vV; void main(){ float f=1.0-vUv.y; float c=clamp(abs(dot(normalize(vN),normalize(vV))),0.0,1.0); gl_FragColor=vec4(vec3(0.05,0.5,0.2)*f*f*c*c*c*smoothstep(0.0,0.06,vUv.y)*0.32,1.0); }',
      }),
    )
    group.add(hot, wire, shaft)
    scene.add(group)
    return { ...t, group, hot, wire, at: new THREE.Vector3(p.x + t.x, p.y, p.z + t.z) }
  })

  // Motes: dust in the lamplight, and a little code coming off the void.
  const motes = new Float32Array(900 * 3)
  for (let i = 0; i < 900; i++) motes.set([(Math.random() - 0.5) * 90, Math.random() * 22 - 8, (Math.random() - 0.5) * 100 - 6], i * 3)
  const dustGeometry = new THREE.BufferGeometry()
  dustGeometry.setAttribute('position', new THREE.BufferAttribute(motes, 3))
  const dust = new THREE.Points(dustGeometry, new THREE.ShaderMaterial({
    uniforms: { ...shared, uDpr: { value: ratio } }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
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

  const resize = () => {
    const w = canvas.clientWidth || window.innerWidth
    const h = canvas.clientHeight || window.innerHeight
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
  let view = { yaw: 0.72, pitch: 0.62, far: 17 }
  const want = { ...view }
  const stick = { x: 0, y: 0 }
  const keys = new Set<string>()
  const focus = new THREE.Vector3(px, 1, pz)
  const from = new THREE.Vector3()
  const look = new THREE.Vector3()

  const say = (who: string, text: string) => onHud({ line: { who, text, key: ++lineKey } })
  const wave = (x: number, y: number, z: number, strength = 1) => {
    shared.uWave.value[waveNext].set(x, y, z, 0)
    shared.uWaveFade.value[waveNext] = strength
    waveNext = (waveNext + 1) % WAVES
  }

  const near = () => {
    const tear = tears.find((t) => !progress.found.includes(t.id) && Math.hypot(t.at.x - px, t.at.z - pz) < 2.3)
    if (tear) return { kind: 'tear' as const, tear, prompt: tear.name }
    if (!gateOpen(progress) && Math.hypot(px - byId.gate.x, pz - (byId.gate.z - 4)) < 3.4) return { kind: 'gate' as const, prompt: 'try the door' }
    let best = -1
    let dist = 2
    crowd.workers.forEach((w, i) => {
      if (w.livery === 'warden') return
      const d = Math.hypot(w.root.position.x - px, w.root.position.z - pz)
      if (d < dist) { dist = d; best = i }
    })
    return best >= 0 ? { kind: 'worker' as const, index: best, prompt: 'talk' } : null
  }

  const act = () => {
    if (phase !== 'play') return
    const n = near()
    if (!n) return
    if (n.kind === 'gate') return say('teeny', LINES.gateShut)
    if (n.kind === 'worker') {
      if (n.index < haulers.length) haulers[n.index].stare = 3.4
      return say(`worker ${String(n.index + 11).padStart(3, '0')}`, chatter(progress.found.length, n.index * 3 + clock))
    }
    const before = progress
    progress = find(progress, n.tear.id)
    if (progress === before) return
    wave(n.tear.at.x, n.tear.at.y + 1, n.tear.at.z, 1)
    shock = 1.5
    haulers.forEach((h) => { h.stare = Math.max(h.stare, 2 + Math.random()) })
    onHud({ found: progress.found.length })
    say('teeny', n.tear.line)
    if (n.tear.id === 'board') terrain.say([['Who is writing', '#8dffb0'], ['this?', '#8dffb0'], ['> teeny', '#ffd23d']])
    window.setTimeout(() => {
      if (disposed || phase !== 'play') return
      if (gateOpen(progress)) say('teeny', LINES.open)
      else if (hunted(progress) && !hunted(before)) say('teeny', LINES.hunted)
    }, 6500)
  }

  const wake = () => {
    if (phase !== 'play' || clock < waveReady) return
    waveReady = clock + 2.4
    wave(px, py + 0.8, pz, 1)
  }
  const hop = () => { if (phase === 'play' && lift === 0) rise = 6.4 }

  const reset = () => {
    ;[px, pz] = SPAWN
    py = lift = rise = speed = 0
    yaw = 0
    guards.forEach((g) => { [g.x, g.z] = g.home })
  }

  const begin = () => {
    phase = 'play'
    Object.assign(want, { yaw: 0.72, pitch: 0.62, far: 17 })
    onHud({ phase })
    say('teeny', LINES.start)
  }
  const again = () => {
    progress = START
    leaving = 0
    cage.outside(false)
    if (scene.fog) (scene.fog as THREE.FogExp2).density = 0.0125
    terrain.say([['What worked?', '#8dffb0'], ['What failed?', '#ffb45a'], ['Improve strategy', '#e8fff0']])
    reset()
    focus.set(px, 1, pz)
    view = { ...want }
    onHud({ found: 0 })
    begin()
  }

  // --- hands
  const typing = (e: KeyboardEvent) => e.metaKey || e.ctrlKey || e.altKey
  const down = (e: KeyboardEvent) => {
    if (typing(e) || phase !== 'play') return
    // A focused button keeps its own space and enter.
    if (e.target instanceof HTMLElement && e.target.closest('a,button') && (e.code === 'Space' || e.code === 'Enter')) return
    if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Space'].includes(e.code)) e.preventDefault()
    keys.add(e.code)
    if (e.repeat) return
    if (e.code === 'KeyE' || e.code === 'Enter') act()
    if (e.code === 'KeyQ') wake()
    if (e.code === 'Space') hop()
  }
  const up = (e: KeyboardEvent) => keys.delete(e.code)
  const blur = () => keys.clear()
  let drag: { id: number; x: number; y: number } | null = null
  const grab = (e: PointerEvent) => {
    if (phase !== 'play') return
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY }
    canvas.setPointerCapture(e.pointerId)
  }
  const pull = (e: PointerEvent) => {
    if (!drag || drag.id !== e.pointerId) return
    want.yaw -= (e.clientX - drag.x) * 0.005
    want.pitch = Math.min(1.2, Math.max(0.16, want.pitch + (e.clientY - drag.y) * 0.004))
    drag.x = e.clientX
    drag.y = e.clientY
  }
  const drop = () => { drag = null }
  const zoom = (e: WheelEvent) => {
    if (phase !== 'play') return
    e.preventDefault()
    want.far = Math.min(34, Math.max(7, want.far * Math.exp(e.deltaY * 0.001)))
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
    const push = Math.min(1, Math.hypot(ix, iz))
    const run = keys.has('ShiftLeft') || keys.has('ShiftRight') || Math.hypot(stick.x, stick.y) > 0.92
    speed += ((push > 0.05 ? push * (run ? RUN : WALK) : 0) - speed) * Math.min(1, dt * 11)
    if (push > 0.05) {
      const a = Math.atan2(ix, iz) + view.yaw
      yaw = turnTo(yaw, a, dt * 12)
      ;[px, pz] = slide(px, pz, Math.sin(a) * speed * dt, Math.cos(a) * speed * dt, RADIUS, gateOpen(progress))
    }
    for (const w of crowd.workers) {
      const dx = px - w.root.position.x
      const dz = pz - w.root.position.z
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
      const blocked = (phase === 'play' && ahead(px, pz, 1.35)) || haulers.some((o, k) => k !== i && ahead(o.x, o.z, 1.25) && (k < i || Math.hypot(o.x - h.x, o.z - h.z) > 0.7))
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
      const [x, z] = [p.x + s.x, p.z + s.z]
      const dist = Math.hypot(px - x, pz - z)
      const turned = dist < 3 || gateOpen(progress) ? Math.atan2(px - x, pz - z) : s.yaw
      w.root.position.set(x, p.y, z)
      w.root.rotation.y = turnTo(w.root.rotation.y, turned, dt * 5)
      w.pose(clock + i * 2.3, 0, Math.sin(clock * 0.6 + i * 2) * 0.12)
    })
  }

  const moveGuards = (dt: number) => {
    const chasing = phase === 'play' && hunted(progress)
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
        say('teeny', LINES.caught)
      }
    })
  }

  const ease = (t: number) => { const c = Math.min(1, Math.max(0, t)); return c * c * (3 - 2 * c) }

  const aim = (dt: number) => {
    if (phase === 'title') {
      const a = still ? 0.75 : 0.75 + Math.sin(clock * 0.07) * 0.35
      from.set(Math.sin(a) * 47, 27 + Math.sin(clock * 0.1) * (still ? 0 : 2), Math.cos(a) * 47)
      camera.position.copy(from)
      camera.lookAt(look.set(-4, -7, -4))
      return
    }
    if (phase === 'leaving' || phase === 'out') {
      leaving += dt
      // Out through the door, then back and back until the whole cage is one of many.
      const t = still ? 12 : leaving
      const k = ease(t / 11)
      const far = 16 + Math.pow(k, 2.2) * 640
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
    view.yaw += (want.yaw - view.yaw) * s
    view.pitch += (want.pitch - view.pitch) * s
    view.far += (want.far - view.far) * Math.min(1, dt * 4)
    focus.lerp(look.set(px, py + 1.1, pz), Math.min(1, dt * 7))
    from.set(Math.sin(view.yaw) * Math.cos(view.pitch), Math.sin(view.pitch), Math.cos(view.yaw) * Math.cos(view.pitch)).multiplyScalar(view.far)
    camera.position.copy(focus).add(from)
    if (shock > 0 && !still) camera.position.x += Math.sin(clock * 60) * 0.05 * shock
    camera.lookAt(focus)
  }

  const tick = (dt: number) => {
    clock += dt
    if (phase === 'play') movePlayer(dt)
    moveHaulers(dt)
    moveGuards(dt)
    shock = Math.max(0, shock - dt)

    teeny.root.position.set(px, py + lift, pz)
    teeny.root.rotation.y = phase === 'title' ? 0.7 : yaw
    teeny.root.visible = phase === 'title' || phase === 'play'
    teeny.pose(clock, phase === 'play' ? speed / WALK : 0, Math.min(1, lift), shock > 0 ? 'shock' : hunted(progress) ? 'cross' : 'happy')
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
    const reach = phase === 'title' || phase === 'leaving' || phase === 'out' ? 62 : 26
    if (moon.shadow.camera.right !== reach) {
      moon.shadow.camera.left = moon.shadow.camera.bottom = -reach
      moon.shadow.camera.right = moon.shadow.camera.top = reach
      moon.shadow.camera.updateProjectionMatrix()
    }
    moon.target.position.set(Math.round(centre.x / texel) * texel, 0, Math.round(centre.z / texel) * texel)
    moon.position.copy(moon.target.position).add(from.set(26, 48, 17))

    if (phase === 'play') {
      const p = near()?.prompt ?? null
      if (p !== prompt) onHud({ prompt: (prompt = p) })
      const on = platformAt(px, pz)
      const name = on ? (on.id === 'core' ? 'the core' : on.id === 'gate' ? 'the front door' : on.sign.toLowerCase()) : place
      if (name !== place) onHud({ place: (place = name) })
    }
  }

  let disposed = false
  let frame = 0
  let last = performance.now()
  let slow = 0
  let tier = 0
  const loop = (now: number) => {
    frame = requestAnimationFrame(loop)
    const took = (now - last) / 1000
    last = now
    tick(Math.min(took, 0.05))
    renderer.info.reset()
    composer.render()
    // A machine that can't keep up gives away the expensive things first.
    if (!document.hidden && took < 1) slow = slow * 0.97 + (took > 0.03 ? 1 : 0) * 0.03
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
    begin, again, act, wake, hop,
    stick(x, y) { stick.x = x; stick.y = y },
    dispose() {
      disposed = true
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
        at: () => ({ px, pz, phase, found: progress.found, tier, calls: renderer.info.render, guards: guards.map((g) => [g.x, g.z]) }),
        hold() { tier = 9 },
      },
    })
  }
  return world
}

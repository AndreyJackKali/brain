import { afterEach, describe, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import type { TopicId } from './about'
import { EMPTY_PURSE } from './activities'
import { FIRST_LOOK } from './bodies'
import type { Hud } from './game'

const setPixelRatioSpy = vi.fn()
const rendererDisposeSpy = vi.fn()
const composerDisposeSpy = vi.fn()
const soundStartSpy = vi.fn()

vi.mock('three', async (importOriginal) => {
  const actual = await importOriginal<typeof import('three')>()
  class MockWebGLRenderer {
    shadowMap = { enabled: false, type: 0 }
    toneMapping = 0
    toneMappingExposure = 1
    info = { reset: vi.fn(), render: { calls: 0 } }
    setPixelRatio = setPixelRatioSpy
    setSize = vi.fn()
    render = vi.fn()
    dispose = rendererDisposeSpy
  }
  class MockPMREMGenerator {
    fromScene = vi.fn(() => ({ texture: new actual.Texture(), dispose: vi.fn() }))
    dispose = vi.fn()
  }
  return { ...actual, WebGLRenderer: MockWebGLRenderer, PMREMGenerator: MockPMREMGenerator }
})

vi.mock('postprocessing', () => ({
  BlendFunction: { OVERLAY: 0 },
  ToneMappingMode: { ACES_FILMIC: 0 },
  EffectComposer: class {
    addPass = vi.fn()
    setSize = vi.fn()
    render = vi.fn()
    dispose = composerDisposeSpy
  },
  RenderPass: class {},
  EffectPass: class {},
  BloomEffect: class {},
  NoiseEffect: class { blendMode = { opacity: { value: 0 } } },
  ToneMappingEffect: class {},
  VignetteEffect: class {},
  SMAAEffect: class {},
}))

vi.mock('n8ao', () => ({
  N8AOPostPass: class {
    enabled = true
    configuration = { aoRadius: 0, distanceFalloff: 0, intensity: 0, color: null as unknown, gammaCorrection: false }
    setQualityMode = vi.fn()
  },
}))

vi.mock('./materials', async () => {
  const T = await import('three')
  return {
    WAVES: 4,
    sharedUniforms: () => ({
      uTime: { value: 0 },
      uAwake: { value: 0 },
      uGlyphs: { value: new T.Texture() },
      uWave: { value: Array.from({ length: 4 }, () => new T.Vector4(0, 0, 0, -1)) },
      uWaveFade: { value: [0, 0, 0, 0] },
    }),
    buildMaterials: () => ({}),
  }
})

vi.mock('./terrain', async () => {
  const T = await import('three')
  return {
    buildTerrain: () => ({
      group: new T.Group(),
      pods: [],
      say: vi.fn(),
      door: vi.fn(),
      tick: vi.fn(),
    }),
  }
})

vi.mock('./cage', async () => {
  const T = await import('three')
  return {
    CAGE_CENTRE: new T.Vector3(0, 0, 0),
    buildCage: () => ({ group: new T.Group(), outside: vi.fn() }),
  }
})

vi.mock('./bodies', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./bodies')>()
  const T = await import('three')
  return {
    ...actual,
    blackHoodie: () => new T.Texture(),
    buildHero: () => ({ root: new T.Group(), drawn: new T.Group(), dress: vi.fn(), pose: vi.fn() }),
    buildTeeny: () => ({ root: new T.Group(), trunk: new T.Group(), pose: vi.fn() }),
    Crowd: class {
      group = new T.Group()
      workers: { livery: string; root: THREE.Group; pose: () => void }[] = []
      constructor(defs: { livery: string }[]) {
        this.workers = defs.map((d) => ({ livery: d.livery, root: new T.Group(), pose: () => {} }))
      }
      sync = vi.fn()
    },
  }
})

let capturedCamera: THREE.PerspectiveCamera | null = null

vi.mock('./bubbles', () => ({
  createBubbles: (_el: HTMLElement, cam: THREE.PerspectiveCamera) => {
    capturedCamera = cam
    return { think: vi.fn(() => false), tick: vi.fn(), dispose: vi.fn() }
  },
}))

vi.mock('./sound', () => ({
  createSound: () => ({
    start: soundStartSpy,
    tear: vi.fn(),
    spark: vi.fn(),
    wrong: vi.fn(),
    win: vi.fn(),
    mute: vi.fn(),
    close: vi.fn(),
  }),
}))

vi.mock('./guide', () => ({
  createGuide: () => ({ load: vi.fn(), see: vi.fn((id: TopicId) => [id]), spots: () => [], tick: vi.fn() }),
}))

let triggerShop: (() => void) | null = null

vi.mock('./fun', async () => {
  const T = await import('three')
  return {
    lightShaft: () => new T.Group(),
    keeperAt: () => 0,
    createFun: (opts: { shop(): void }) => {
      triggerShop = opts.shop
      return {
        spots: () => [],
        sitting: () => false,
        stand: vi.fn(),
        dropEverything: vi.fn(),
        reset: vi.fn(),
        tick: vi.fn(),
        job: () => '',
        target: () => null,
        ball: () => [0, 0],
      }
    },
  }
})

vi.mock('./cast', () => ({
  createCast: () => ({
    everyone: [],
    solid: [],
    think: () => '',
    spots: () => [],
    reset: vi.fn(),
    tick: vi.fn(),
    dog: () => [0, 0],
  }),
}))

vi.mock('./teeny', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./teeny')>()
  return {
    ...actual,
    createTeeny: () => ({
      me: { x: 0, z: 0, yaw: 0, speed: 0 },
      greet: vi.fn(),
      fetch: vi.fn(),
      following: () => false,
      follow: vi.fn(),
      working: () => false,
      shift: () => ({ id: 'home', key: 'home', doing: 'resting', duty: { on: 'home', say: ['hi'], thoughts: ['hm'] } }),
      tick: vi.fn(),
    }),
  }
})

import { createWorld } from './game'

function setupEnv(devicePixelRatio: number | undefined = 1) {
  const origWindow = globalThis.window
  const origDocument = globalThis.document
  const origResizeObserver = globalThis.ResizeObserver
  const origRaf = globalThis.requestAnimationFrame
  const origCaf = globalThis.cancelAnimationFrame

  const fakeWindow = {
    innerWidth: 1024,
    innerHeight: 768,
    devicePixelRatio,
    matchMedia: () => ({ matches: false }),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    setTimeout: globalThis.setTimeout.bind(globalThis),
    clearTimeout: globalThis.clearTimeout.bind(globalThis),
  }
  Object.defineProperty(globalThis, 'window', { value: fakeWindow, configurable: true, writable: true })
  Object.defineProperty(globalThis, 'document', { value: { hidden: false }, configurable: true, writable: true })
  Object.defineProperty(globalThis, 'ResizeObserver', {
    value: class {
      observe = vi.fn()
      disconnect = vi.fn()
    },
    configurable: true,
    writable: true,
  })
  Object.defineProperty(globalThis, 'requestAnimationFrame', { value: vi.fn(() => 1), configurable: true, writable: true })
  Object.defineProperty(globalThis, 'cancelAnimationFrame', { value: vi.fn(), configurable: true, writable: true })

  return {
    restore: () => {
      Object.defineProperty(globalThis, 'window', { value: origWindow, configurable: true, writable: true })
      Object.defineProperty(globalThis, 'document', { value: origDocument, configurable: true, writable: true })
      Object.defineProperty(globalThis, 'ResizeObserver', { value: origResizeObserver, configurable: true, writable: true })
      Object.defineProperty(globalThis, 'requestAnimationFrame', { value: origRaf, configurable: true, writable: true })
      Object.defineProperty(globalThis, 'cancelAnimationFrame', { value: origCaf, configurable: true, writable: true })
    },
  }
}

function makeCanvas() {
  const handlers = new Map<string, (e: unknown) => void>()
  const canvas = {
    clientWidth: 1024,
    clientHeight: 768,
    addEventListener: vi.fn((type: string, fn: (e: unknown) => void) => {
      handlers.set(type, fn)
    }),
    removeEventListener: vi.fn(),
    setPointerCapture: vi.fn(),
    releasePointerCapture: vi.fn(),
  } as unknown as HTMLCanvasElement
  return { canvas, emit: (type: string, ev: unknown) => handlers.get(type)?.(ev) }
}

function makeOverlay() {
  return {
    bubbles: {} as HTMLElement,
    job: { textContent: '' } as HTMLElement,
    teeny: { textContent: '' } as HTMLElement,
  }
}

afterEach(() => {
  setPixelRatioSpy.mockClear()
  rendererDisposeSpy.mockClear()
  composerDisposeSpy.mockClear()
  soundStartSpy.mockClear()
  capturedCamera = null
  triggerShop = null
})

describe('createWorld DPR, zoom NaN, modal sync, and idempotent post-dispose guards', () => {
  it('sanitizes non-positive or undefined devicePixelRatio and ignores NaN wheel deltaY zoom events', () => {
    const env = setupEnv(undefined)
    try {
      const { canvas, emit } = makeCanvas()
      const world = createWorld(
        canvas,
        makeOverlay(),
        { display: 'sans-serif', mono: 'monospace' },
        false,
        { look: FIRST_LOOK, purse: EMPTY_PURSE, seen: [] },
        () => {},
      )
      expect(setPixelRatioSpy).toHaveBeenCalledWith(1)

      world.begin()
      emit('wheel', { deltaY: Number.NaN, preventDefault: vi.fn() })
      const dbg = (window as unknown as { __world: { step(s: number): void } }).__world
      dbg.step(0.1)
      expect(capturedCamera).not.toBeNull()
      expect(Number.isFinite(capturedCamera!.position.x)).toBe(true)
      expect(Number.isFinite(capturedCamera!.position.y)).toBe(true)
      expect(Number.isFinite(capturedCamera!.position.z)).toBe(true)
      world.dispose()
    } finally {
      env.restore()
    }
  })

  it('keeps shop and topic modal locks independent, rejects unknown TopicIds, and clears modals on again()', () => {
    const env = setupEnv(1)
    try {
      const { canvas } = makeCanvas()
      const hudChanges: Partial<Hud>[] = []
      const world = createWorld(
        canvas,
        makeOverlay(),
        { display: 'sans-serif', mono: 'monospace' },
        false,
        { look: FIRST_LOOK, purse: EMPTY_PURSE, seen: [] },
        (change) => hudChanges.push(change),
      )
      world.begin()
      const dbg = (window as unknown as {
        __world: { step(s: number): void; at(): { px: number; pz: number } }
      }).__world
      const startPos = dbg.at()

      // leaveShop() must NOT unlock player movement while a valid topic modal remains open.
      world.read('me')
      world.leaveShop()
      world.stick(1, 0)
      dbg.step(0.15)
      expect(dbg.at().px).toBeCloseTo(startPos.px)

      // Conversely, read(null) must NOT unlock movement while the hat shop modal remains open.
      world.read(null)
      triggerShop?.()
      world.read(null)
      world.stick(1, 0)
      dbg.step(0.15)
      expect(dbg.at().px).toBeCloseTo(startPos.px)

      // Unknown TopicId must not soft-lock player movement with all topic articles hidden.
      world.leaveShop()
      world.read('nonexistent-topic' as TopicId)
      world.stick(1, 0)
      dbg.step(0.2)
      expect(dbg.at().px).not.toBeCloseTo(startPos.px)

      // Restarting via again() while a modal is open must clear the modal lock so play resumes unlocked.
      world.read('me')
      world.again()
      const afterRestart = dbg.at()
      world.stick(1, 0)
      dbg.step(0.2)
      expect(dbg.at().px).not.toBeCloseTo(afterRestart.px)
      world.dispose()
    } finally {
      env.restore()
    }
  })

  it('disposes GPU resources at most once and blocks post-dispose methods from restarting audio or mutating HUD', () => {
    const env = setupEnv(1)
    try {
      const { canvas } = makeCanvas()
      const onHud = vi.fn()
      const world = createWorld(
        canvas,
        makeOverlay(),
        { display: 'sans-serif', mono: 'monospace' },
        false,
        { look: FIRST_LOOK, purse: EMPTY_PURSE, seen: [] },
        onHud,
      )
      world.dispose()
      world.dispose()
      expect(rendererDisposeSpy).toHaveBeenCalledTimes(1)
      expect(composerDisposeSpy).toHaveBeenCalledTimes(1)

      onHud.mockClear()
      soundStartSpy.mockClear()
      world.mirror()
      world.begin()
      world.again()
      world.read('me')
      expect(soundStartSpy).not.toHaveBeenCalled()
      expect(onHud).not.toHaveBeenCalled()
    } finally {
      env.restore()
    }
  })
})

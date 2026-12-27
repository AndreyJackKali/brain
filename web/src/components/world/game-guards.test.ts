import { afterEach, describe, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { EMPTY_PURSE } from './activities'
import { FIRST_LOOK } from './bodies'

vi.mock('three', async (importOriginal) => {
  const actual = await importOriginal<typeof import('three')>()
  class MockWebGLRenderer {
    shadowMap = { enabled: false, type: 0 }
    toneMapping = 0
    toneMappingExposure = 1
    info = { reset: vi.fn(), render: { calls: 0 } }
    setPixelRatio = vi.fn()
    setSize = vi.fn()
    render = vi.fn()
    dispose = vi.fn()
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
    dispose = vi.fn()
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

vi.mock('./bubbles', () => ({
  createBubbles: () => ({ think: vi.fn(() => false), tick: vi.fn(), dispose: vi.fn() }),
}))

vi.mock('./sound', () => ({
  createSound: () => ({
    start: vi.fn(),
    tear: vi.fn(),
    spark: vi.fn(),
    wrong: vi.fn(),
    win: vi.fn(),
    mute: vi.fn(),
    close: vi.fn(),
  }),
}))

vi.mock('./guide', () => ({
  createGuide: () => ({ load: vi.fn(), see: vi.fn(() => []), spots: () => [], tick: vi.fn() }),
}))

vi.mock('./fun', async () => {
  const T = await import('three')
  return {
    lightShaft: () => new T.Group(),
    keeperAt: () => 0,
    createFun: () => ({
      spots: () => [],
      sitting: () => false,
      stand: vi.fn(),
      dropEverything: vi.fn(),
      reset: vi.fn(),
      tick: vi.fn(),
      job: () => '',
      target: () => null,
      ball: () => [0, 0],
    }),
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

const teenyTick = vi.fn()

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
      tick: teenyTick,
    }),
  }
})

import { createWorld } from './game'

function setupEnv() {
  const origWindow = globalThis.window
  const origDocument = globalThis.document
  const origResizeObserver = globalThis.ResizeObserver
  const origRaf = globalThis.requestAnimationFrame
  const origCaf = globalThis.cancelAnimationFrame

  let rafCb: FrameRequestCallback | null = null
  const fakeWindow = {
    innerWidth: 1024,
    innerHeight: 768,
    devicePixelRatio: 1,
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
  Object.defineProperty(globalThis, 'requestAnimationFrame', {
    value: vi.fn((cb: FrameRequestCallback) => {
      rafCb = cb
      return 1
    }),
    configurable: true,
    writable: true,
  })
  Object.defineProperty(globalThis, 'cancelAnimationFrame', { value: vi.fn(), configurable: true, writable: true })

  return {
    runFrame: (now: number) => rafCb?.(now),
    restore: () => {
      Object.defineProperty(globalThis, 'window', { value: origWindow, configurable: true, writable: true })
      Object.defineProperty(globalThis, 'document', { value: origDocument, configurable: true, writable: true })
      Object.defineProperty(globalThis, 'ResizeObserver', { value: origResizeObserver, configurable: true, writable: true })
      Object.defineProperty(globalThis, 'requestAnimationFrame', { value: origRaf, configurable: true, writable: true })
      Object.defineProperty(globalThis, 'cancelAnimationFrame', { value: origCaf, configurable: true, writable: true })
    },
  }
}

function makeInteractiveCanvas() {
  const handlers = new Map<string, (e: unknown) => void>()
  const canvas = {
    clientWidth: 1024,
    clientHeight: 768,
    addEventListener: vi.fn((type: string, fn: (e: unknown) => void) => {
      handlers.set(type, fn)
    }),
    removeEventListener: vi.fn(),
    setPointerCapture: vi.fn(() => {
      throw new Error('synthetic pointer')
    }),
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
  teenyTick.mockClear()
})

describe('createWorld frame delta, stick, and pointer guards', () => {
  it('clamps negative or NaN rAF timestamps so tick never receives negative or NaN dt', () => {
    const env = setupEnv()
    try {
      const { canvas } = makeInteractiveCanvas()
      const world = createWorld(
        canvas,
        makeOverlay(),
        { display: 'sans-serif', mono: 'monospace' },
        false,
        { look: FIRST_LOOK, purse: EMPTY_PURSE, seen: [] },
        () => {},
      )
      env.runFrame(-5000)
      env.runFrame(Number.NaN)
      expect(teenyTick).toHaveBeenCalledTimes(2)
      for (const [dt, clock] of teenyTick.mock.calls) {
        expect(Number.isFinite(dt)).toBe(true)
        expect(dt).toBeGreaterThanOrEqual(0)
        expect(Number.isFinite(clock)).toBe(true)
        expect(clock).toBeGreaterThanOrEqual(0)
      }
      world.dispose()
    } finally {
      env.restore()
    }
  })

  it('guards non-finite stick axes and modal-open stick updates from poisoning player coordinates', () => {
    const env = setupEnv()
    try {
      const { canvas } = makeInteractiveCanvas()
      const world = createWorld(
        canvas,
        makeOverlay(),
        { display: 'sans-serif', mono: 'monospace' },
        false,
        { look: FIRST_LOOK, purse: EMPTY_PURSE, seen: [] },
        () => {},
      )
      world.begin()
      world.stick(Number.NaN, 0.5)
      const dbg = (window as unknown as {
        __world: { step(s: number): void; at(): { px: number; pz: number } }
      }).__world
      dbg.step(0.1)
      expect(Number.isFinite(dbg.at().px)).toBe(true)
      expect(Number.isFinite(dbg.at().pz)).toBe(true)

      // Stick input while reading a topic modal is ignored rather than stored for later movement.
      const before = dbg.at()
      world.read('me')
      world.stick(1, 0)
      world.read(null)
      dbg.step(0.1)
      expect(dbg.at().px).toBeCloseTo(before.px)
      world.dispose()
    } finally {
      env.restore()
    }
  })

  it('survives throwing setPointerCapture and ignores unrelated pointerup IDs during camera drag', () => {
    const env = setupEnv()
    try {
      const { canvas, emit } = makeInteractiveCanvas()
      const world = createWorld(
        canvas,
        makeOverlay(),
        { display: 'sans-serif', mono: 'monospace' },
        false,
        { look: FIRST_LOOK, purse: EMPTY_PURSE, seen: [] },
        () => {},
      )
      world.begin()
      expect(() => emit('pointerdown', { pointerId: 1, clientX: 100, clientY: 100 })).not.toThrow()
      // Unrelated secondary touch lift (pointerId 2) must not cancel pointer 1's active orbit drag.
      emit('pointerup', { pointerId: 2 })
      emit('pointermove', { pointerId: 1, clientX: 300, clientY: 100 })
      world.stick(1, 0)
      const dbg = (window as unknown as {
        __world: { step(s: number): void; at(): { px: number; pz: number } }
      }).__world
      dbg.step(0.2)
      const movedWithOrbit = dbg.at().px

      // Compare against default yaw (0.72) without orbit drag: pointer 1's drag rotated want.yaw by -1.0 rad.
      world.again()
      world.stick(1, 0)
      dbg.step(0.2)
      expect(movedWithOrbit).not.toBeCloseTo(dbg.at().px, 2)
      world.dispose()
    } finally {
      env.restore()
    }
  })
})

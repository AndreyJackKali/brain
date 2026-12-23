import { afterEach, describe, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { EMPTY_PURSE } from './activities'
import { FIRST_LOOK } from './bodies'
import { byId } from './layout'
import { LINES, TEARS } from './story'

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
      uWave: { value: Array.from({ length: 4 }, () => new T.Vector4()) },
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
      tick: vi.fn(),
    }),
  }
})

vi.mock('./cage', async () => {
  const T = await import('three')
  return {
    CAGE_CENTRE: new T.Vector3(0, 0, 0),
    buildCage: () => ({ group: new T.Group(), outside: vi.fn(), tick: vi.fn() }),
  }
})

vi.mock('./bodies', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./bodies')>()
  const T = await import('three')
  return {
    ...actual,
    blackHoodie: () => new T.Texture(),
    buildHero: () => ({ root: new T.Group(), drawn: new T.Group(), dress: vi.fn(), pose: vi.fn() }),
    buildTeeny: () => ({ root: new T.Group(), dress: vi.fn(), pose: vi.fn() }),
    Crowd: class {
      group = new T.Group()
      workers: { livery: string; root: THREE.Group; pose: () => void }[] = []
      constructor(defs: { livery: string }[]) {
        this.workers = defs.map((d) => ({ livery: d.livery, root: new T.Group(), pose: () => {} }))
      }
      tick = vi.fn()
    },
  }
})

vi.mock('./bubbles', () => ({
  createBubbles: () => ({ say: vi.fn(), tick: vi.fn(), dispose: vi.fn() }),
}))

vi.mock('./sound', () => ({
  createSound: () => ({
    start: vi.fn(),
    tear: vi.fn(),
    spark: vi.fn(),
    wrong: vi.fn(),
    step: vi.fn(),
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
    keeperAt: () => [0, 0],
    createFun: () => ({
      spots: () => [],
      sitting: () => false,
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
      me: { x: 0, z: 0 },
      greet: vi.fn(),
      following: () => false,
      follow: vi.fn(),
      working: () => false,
      shift: () => ({ id: 'home', key: 'home', doing: 'resting', duty: { on: 'home', say: ['hi'] } }),
      tick: vi.fn(),
    }),
  }
})

import { canOrbitCamera, createWorld, safeViewportSize, type Hud } from './game'

function setupDomGlobals() {
  const origWindow = globalThis.window
  const origDocument = globalThis.document
  const origResizeObserver = globalThis.ResizeObserver
  const origRaf = globalThis.requestAnimationFrame
  const origCaf = globalThis.cancelAnimationFrame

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
  Object.defineProperty(globalThis, 'requestAnimationFrame', { value: vi.fn(() => 1), configurable: true, writable: true })
  Object.defineProperty(globalThis, 'cancelAnimationFrame', { value: vi.fn(), configurable: true, writable: true })

  return () => {
    Object.defineProperty(globalThis, 'window', { value: origWindow, configurable: true, writable: true })
    Object.defineProperty(globalThis, 'document', { value: origDocument, configurable: true, writable: true })
    Object.defineProperty(globalThis, 'ResizeObserver', { value: origResizeObserver, configurable: true, writable: true })
    Object.defineProperty(globalThis, 'requestAnimationFrame', { value: origRaf, configurable: true, writable: true })
    Object.defineProperty(globalThis, 'cancelAnimationFrame', { value: origCaf, configurable: true, writable: true })
  }
}

function makeCanvas() {
  return {
    clientWidth: 1024,
    clientHeight: 768,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    setPointerCapture: vi.fn(),
  } as unknown as HTMLCanvasElement
}

function makeOverlay() {
  return {
    bubbles: {} as HTMLElement,
    job: { textContent: '' } as HTMLElement,
    teeny: { textContent: '' } as HTMLElement,
  }
}

function jumpToTear(index: number) {
  const tear = TEARS[index]
  const plat = byId[tear.on]
  const dbg = (window as unknown as { __world: { jump(x: number, z: number): void } }).__world
  dbg.jump(plat.x + tear.x, plat.z + tear.z)
}

afterEach(() => {
  vi.useRealTimers()
})

describe('safeViewportSize', () => {
  it('returns null when resolved viewport width or height is non-positive or non-finite', () => {
    expect(safeViewportSize(0, 0, 0, 600)).toBeNull()
    expect(safeViewportSize(0, 0, 800, 0)).toBeNull()
    expect(safeViewportSize(-10, 500, 800, 600)).toBeNull()
    expect(safeViewportSize(Number.NaN, 500, 0, 600)).toBeNull()
  })

  it('prefers canvas dimensions when positive and falls back to window dimensions otherwise', () => {
    expect(safeViewportSize(1024, 768, 800, 600)).toEqual([1024, 768])
    expect(safeViewportSize(0, 0, 800, 600)).toEqual([800, 600])
  })
})

describe('canOrbitCamera', () => {
  it('allows camera drag and zoom only during play when no modal is open', () => {
    expect(canOrbitCamera('play', false)).toBe(true)
    expect(canOrbitCamera('play', true)).toBe(false)
    expect(canOrbitCamera('title', false)).toBe(false)
    expect(canOrbitCamera('dress', false)).toBe(false)
    expect(canOrbitCamera('leaving', false)).toBe(false)
    expect(canOrbitCamera('out', false)).toBe(false)
  })
})

describe('createWorld tear timer cleanup', () => {
  it('cancels pending tear follow-up timers when again() resets the run', () => {
    vi.useFakeTimers()
    const restore = setupDomGlobals()
    try {
      const hudChanges: Partial<Hud>[] = []
      const world = createWorld(
        makeCanvas(),
        makeOverlay(),
        { display: 'sans-serif', mono: 'monospace' },
        false,
        { look: FIRST_LOOK, purse: EMPTY_PURSE, seen: [] },
        (change) => hudChanges.push(change),
      )

      world.begin()
      // Collect two tears in run 1 to schedule the 6500ms LINES.hunted timer at t = 6500ms.
      jumpToTear(0)
      world.act()
      jumpToTear(1)
      world.act()
      expect(vi.getTimerCount()).toBe(2)

      // Reset via again() at t = 1000ms: pending timers from run 1 must be cleared.
      vi.advanceTimersByTime(1000)
      world.again()
      expect(vi.getTimerCount()).toBe(0)

      // Collect two tears in run 2 at t = 2000ms (new timer should fire at t = 8500ms, not t = 6500ms).
      vi.advanceTimersByTime(1000)
      jumpToTear(0)
      world.act()
      jumpToTear(1)
      world.act()
      hudChanges.length = 0

      // Advance past run 1's original 6500ms deadline (t = 6600ms) but before run 2's 8500ms deadline.
      vi.advanceTimersByTime(4600)
      expect(hudChanges.some((c) => c.line?.text === LINES.hunted)).toBe(false)

      // Advance past run 2's 8500ms deadline to confirm the new run's own timer fires normally.
      vi.advanceTimersByTime(2000)
      expect(hudChanges.some((c) => c.line?.text === LINES.hunted)).toBe(true)

      world.dispose()
    } finally {
      restore()
    }
  })

  it('cancels pending tear follow-up timers on dispose() so no stale dialogue reaches onHud', () => {
    vi.useFakeTimers()
    const restore = setupDomGlobals()
    try {
      const hudChanges: Partial<Hud>[] = []
      const world = createWorld(
        makeCanvas(),
        makeOverlay(),
        { display: 'sans-serif', mono: 'monospace' },
        false,
        { look: FIRST_LOOK, purse: EMPTY_PURSE, seen: [] },
        (change) => hudChanges.push(change),
      )

      world.begin()
      jumpToTear(0)
      world.act()
      jumpToTear(1)
      world.act()
      expect(vi.getTimerCount()).toBe(2)
      hudChanges.length = 0

      world.dispose()
      expect(vi.getTimerCount()).toBe(0)

      vi.advanceTimersByTime(7000)
      expect(hudChanges.filter((c) => c.line !== undefined)).toEqual([])
    } finally {
      restore()
    }
  })
})

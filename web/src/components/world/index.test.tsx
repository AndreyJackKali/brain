import { describe, expect, it, vi } from 'vitest'
import type { TopicId } from './about'
import { FIRST_HUD, type Hud, type World } from './game'
import { computeStick, createStageSession, readSeen } from './index'

function makeDeferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((r) => { resolve = r })
  return { promise, resolve }
}

describe('computeStick', () => {
  it('returns zero vector when the stick bounding box has zero or negative dimensions', () => {
    expect(computeStick(50, 50, { left: 0, top: 0, width: 0, height: 100 })).toEqual({ x: 0, y: 0 })
    expect(computeStick(50, 50, { left: 0, top: 0, width: 100, height: 0 })).toEqual({ x: 0, y: 0 })
    expect(computeStick(50, 50, { left: 0, top: 0, width: -10, height: 100 })).toEqual({ x: 0, y: 0 })
  })

  it('normalizes offsets inside the box and clamps diagonals to unit length', () => {
    expect(computeStick(50, 50, { left: 0, top: 0, width: 100, height: 100 })).toEqual({ x: 0, y: 0 })
    expect(computeStick(100, 50, { left: 0, top: 0, width: 100, height: 100 })).toEqual({ x: 1, y: 0 })
    const corner = computeStick(100, 100, { left: 0, top: 0, width: 100, height: 100 })
    expect(Math.hypot(corner.x, corner.y)).toBeCloseTo(1, 6)
    expect(corner.x).toBeCloseTo(Math.SQRT1_2, 6)
    expect(corner.y).toBeCloseTo(Math.SQRT1_2, 6)
  })
})

describe('readSeen', () => {
  it('filters unknown or duplicate topic ids and survives malformed storage', () => {
    expect(readSeen(null)).toEqual([])
    expect(readSeen('not-json')).toEqual([])
    expect(readSeen('{}')).toEqual([])
    expect(readSeen(JSON.stringify(['me', 'bogus', 'me', 42, 'x']))).toEqual(['me', 'x'])
  })
})

describe('createStageSession startup topic sync', () => {
  const dummyCanvas = {} as HTMLCanvasElement
  const dummyOverlay = {
    bubbles: {} as HTMLDivElement,
    job: {} as HTMLParagraphElement,
    teeny: {} as HTMLParagraphElement,
  }

  it('replays the latest pre-load hash topic once world creation resolves and saves it as seen', async () => {
    const storage = new Map<string, string>()
    const worldRef: { current: World | null } = { current: null }
    let hud: Hud = FIRST_HUD
    let state: 'building' | 'ready' | 'broken' = 'building'
    const readSpy = vi.fn<(id: TopicId | null) => void>()

    const session = createStageSession({
      worldRef,
      loadStorage: (key) => storage.get(key) ?? null,
      saveStorage: (key, value) => storage.set(key, JSON.stringify(value)),
      onLook: () => {},
      onHud: (updater) => { hud = updater(hud) },
      onState: (next) => { state = next },
    })

    const gameDeferred = makeDeferred<{ createWorld: typeof import('./game').createWorld }>()
    const bootPromise = session.start({
      getCanvas: () => dummyCanvas,
      getOverlay: () => dummyOverlay,
      loadGame: () => gameDeferred.promise,
      fontsReady: Promise.resolve(),
      loadFont: () => Promise.resolve(),
      getFonts: () => ({ display: 'sans-serif', mono: 'monospace' }),
      reducedMotion: () => false,
    })

    // User opens hash topics while world creation is still pending.
    session.followHash('#me')
    expect(hud.topic).toBe('me')
    session.followHash('#find')
    expect(hud.topic).toBe('x')
    expect(readSpy).not.toHaveBeenCalled()

    // Finish world creation: fake world.read records the topic as seen and notifies onHud.
    gameDeferred.resolve({
      createWorld: ((_canvas, _overlay, _fonts, _still, saved, onHud) => {
        const seen = [...saved.seen]
        return {
          read(id: TopicId | null) {
            readSpy(id)
            if (id && !seen.includes(id)) {
              seen.push(id)
              onHud({ seen: [...seen] })
            }
            onHud({ topic: id })
          },
          dispose: vi.fn(),
        } as unknown as World
      }) as typeof import('./game').createWorld,
    })

    await bootPromise

    expect(state).toBe('ready')
    expect(readSpy).toHaveBeenCalledTimes(1)
    expect(readSpy).toHaveBeenCalledWith('x')
    expect(hud.topic).toBe('x')
    expect(hud.seen).toEqual(['x'])
    expect(JSON.parse(storage.get('teeny-world-seen') ?? '[]')).toEqual(['x'])
  })

  it('does not reopen the topic panel if it was closed before world creation finished', async () => {
    const storage = new Map<string, string>()
    const worldRef: { current: World | null } = { current: null }
    let hud: Hud = FIRST_HUD
    let state: 'building' | 'ready' | 'broken' = 'building'
    const readSpy = vi.fn<(id: TopicId | null) => void>()

    const session = createStageSession({
      worldRef,
      loadStorage: (key) => storage.get(key) ?? null,
      saveStorage: (key, value) => storage.set(key, JSON.stringify(value)),
      onLook: () => {},
      onHud: (updater) => { hud = updater(hud) },
      onState: (next) => { state = next },
    })

    const gameDeferred = makeDeferred<{ createWorld: typeof import('./game').createWorld }>()
    const bootPromise = session.start({
      getCanvas: () => dummyCanvas,
      getOverlay: () => dummyOverlay,
      loadGame: () => gameDeferred.promise,
      fontsReady: Promise.resolve(),
      loadFont: () => Promise.resolve(),
      getFonts: () => ({ display: 'sans-serif', mono: 'monospace' }),
      reducedMotion: () => false,
    })

    session.followHash('#me')
    expect(hud.topic).toBe('me')
    // User closes the panel before world creation finishes.
    session.read(null)
    expect(hud.topic).toBeNull()

    gameDeferred.resolve({
      createWorld: (() => ({
        read: readSpy,
        dispose: vi.fn(),
      }) as unknown as World) as typeof import('./game').createWorld,
    })

    await bootPromise

    expect(state).toBe('ready')
    expect(readSpy).not.toHaveBeenCalled()
    expect(hud.topic).toBeNull()
    expect(storage.has('teeny-world-seen')).toBe(false)
  })

  it('ignores an earlier start() after Strict-Mode dispose() and restart', async () => {
    const worldRef: { current: World | null } = { current: null }
    let hud: Hud = FIRST_HUD
    let state: 'building' | 'ready' | 'broken' = 'building'

    const session = createStageSession({
      worldRef,
      loadStorage: () => null,
      saveStorage: () => {},
      onLook: () => {},
      onHud: (updater) => { hud = updater(hud) },
      onState: (next) => { state = next },
    })

    const firstBoot = makeDeferred<{ createWorld: typeof import('./game').createWorld }>()
    const secondBoot = makeDeferred<{ createWorld: typeof import('./game').createWorld }>()
    const firstCreateWorld = vi.fn()
    const secondWorld = { read: vi.fn(), dispose: vi.fn() } as unknown as World
    const secondCreateWorld = vi.fn(() => secondWorld)

    const p1 = session.start({
      getCanvas: () => dummyCanvas,
      getOverlay: () => dummyOverlay,
      loadGame: () => firstBoot.promise,
      fontsReady: Promise.resolve(),
      loadFont: () => Promise.resolve(),
      getFonts: () => ({ display: 'sans-serif', mono: 'monospace' }),
      reducedMotion: () => false,
    })

    // Simulate React Strict Mode cleanup + remount before first boot resolves.
    session.dispose()
    const p2 = session.start({
      getCanvas: () => dummyCanvas,
      getOverlay: () => dummyOverlay,
      loadGame: () => secondBoot.promise,
      fontsReady: Promise.resolve(),
      loadFont: () => Promise.resolve(),
      getFonts: () => ({ display: 'sans-serif', mono: 'monospace' }),
      reducedMotion: () => false,
    })

    firstBoot.resolve({ createWorld: firstCreateWorld as unknown as typeof import('./game').createWorld })
    await p1
    expect(firstCreateWorld).not.toHaveBeenCalled()
    expect(worldRef.current).toBeNull()

    secondBoot.resolve({ createWorld: secondCreateWorld as unknown as typeof import('./game').createWorld })
    await p2
    expect(secondCreateWorld).toHaveBeenCalledTimes(1)
    expect(worldRef.current).toBe(secondWorld)
    expect(state).toBe('ready')
  })
})

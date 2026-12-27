import { describe, expect, it, vi } from 'vitest'
import { FIRST_HUD, type Hud, type World } from './game'
import { computeStick, createStageSession, readSeen } from './index'

describe('world stage computeStick non-finite guards, BOM readSeen, hash back-close, and world replacement cleanup', () => {
  it('returns {x: 0, y: 0} instead of NaN when computeStick receives non-finite coordinates or box bounds', () => {
    for (const [cx, cy, box] of [
      [Number.NaN, 50, { left: 0, top: 0, width: 100, height: 100 }],
      [Number.POSITIVE_INFINITY, 50, { left: 0, top: 0, width: 100, height: 100 }],
      [50, 50, { left: 0, top: 0, width: Number.NaN, height: 100 }],
      [50, 50, { left: Number.NEGATIVE_INFINITY, top: 0, width: 100, height: 100 }],
    ] as const) {
      expect(computeStick(cx, cy, box)).toEqual({ x: 0, y: 0 })
    }
  })

  it('parses UTF-8 BOM-prefixed saved seen topics and rejects non-string runtime inputs', () => {
    expect(readSeen(`\uFEFF${JSON.stringify(['x', 'me'])}`)).toEqual(['me', 'x'])
    expect(readSeen(123 as unknown as string)).toEqual([])
  })

  it('closes an active topic on empty/# hashchange and disposes an existing world before replacing it on start()', async () => {
    const worldRef: { current: World | null } = { current: null }
    let hud: Hud = FIRST_HUD
    const session = createStageSession({
      worldRef,
      loadStorage: () => null,
      saveStorage: () => {},
      onLook: () => {},
      onHud: (u) => { hud = u(hud) },
      onState: () => {},
    })

    // Initial mount empty hash is a no-op; navigating to #rules then back to '' closes the panel.
    session.followHash('')
    expect(hud.topic).toBeNull()
    session.followHash('#rules')
    expect(hud.topic).toBe('rules')
    session.followHash('')
    expect(hud.topic).toBeNull()

    const firstWorld = { read: vi.fn(), dispose: vi.fn() } as unknown as World
    const secondWorld = { read: vi.fn(), dispose: vi.fn() } as unknown as World
    const boot = (w: World) => ({
      getCanvas: () => ({}) as HTMLCanvasElement,
      getOverlay: () => ({
        bubbles: {} as HTMLDivElement,
        job: {} as HTMLParagraphElement,
        teeny: {} as HTMLParagraphElement,
      }),
      loadGame: () => Promise.resolve({ createWorld: (() => w) as unknown as typeof import('./game').createWorld }),
      fontsReady: Promise.resolve(),
      loadFont: () => Promise.resolve(),
      getFonts: () => ({ display: 'sans-serif', mono: 'monospace' }),
      reducedMotion: () => false,
    })

    await session.start(boot(firstWorld))
    expect(worldRef.current).toBe(firstWorld)
    session.followHash('#me')
    expect(firstWorld.read).toHaveBeenCalledWith('me')
    session.followHash('#')
    expect(firstWorld.read).toHaveBeenCalledWith(null)

    await session.start(boot(secondWorld))
    expect(firstWorld.dispose).toHaveBeenCalledTimes(1)
    expect(worldRef.current).toBe(secondWorld)
  })
})

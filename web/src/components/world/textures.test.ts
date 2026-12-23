import { afterEach, describe, expect, it, vi } from 'vitest'
import { glyphs, signBoard, textBoard, tileNoise, writing } from './textures'

const FONTS = { display: 'sans-serif', mono: 'monospace' }

describe('world textures', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('isolates Canvas2D state across board repaints and sets left alignment in writing()', () => {
    const alignAtFillText: string[] = []
    const stack: Array<{ textAlign: string }> = []
    const ctx = {
      textAlign: 'start',
      textBaseline: 'alphabetic',
      fillStyle: '',
      strokeStyle: '',
      globalAlpha: 1,
      lineWidth: 1,
      font: '',
      clearRect: vi.fn(),
      fillRect: vi.fn(),
      strokeRect: vi.fn(),
      beginPath: vi.fn(),
      moveTo: vi.fn(),
      lineTo: vi.fn(),
      stroke: vi.fn(),
      save: vi.fn(() => stack.push({ textAlign: ctx.textAlign })),
      restore: vi.fn(() => {
        const prev = stack.pop()
        if (prev) ctx.textAlign = prev.textAlign
      }),
      fillText: vi.fn(() => alignAtFillText.push(ctx.textAlign)),
    }
    vi.stubGlobal('document', {
      createElement: vi.fn(() => ({ width: 0, height: 0, getContext: () => ctx })),
    })

    const board = signBoard('EXIT', '#35d07a', FONTS)
    expect(alignAtFillText[0]).toBe('center')
    expect(ctx.save).toHaveBeenCalledTimes(1)
    expect(ctx.restore).toHaveBeenCalledTimes(1)
    expect(ctx.textAlign).toBe('start')

    board.repaint(writing([['hello', '#fff']], FONTS))
    expect(alignAtFillText[1]).toBe('left')
    expect(ctx.textAlign).toBe('start')
  })

  it('does not throw when canvas.getContext("2d") returns null', () => {
    vi.stubGlobal('document', {
      createElement: vi.fn(() => ({ width: 0, height: 0, getContext: () => null })),
    })

    expect(() => glyphs()).not.toThrow()
    const b = textBoard([['hi', '#fff']], FONTS)
    expect(() => b.repaint()).not.toThrow()
  })

  it('keeps tileNoise finite for n = 0 and frequencies beyond table bounds while wrapping integer tiles', () => {
    const noise = tileNoise(7)

    // n = 0 and negative frequencies previously divided by 0 (y % 0 -> NaN).
    for (const n of [0, -3]) {
      const val = noise(0.37, 0.73, n)
      expect(Number.isFinite(val)).toBe(true)
      expect(val).toBeGreaterThanOrEqual(0)
      expect(val).toBeLessThanOrEqual(1)
    }

    // n = 68 reaches index 67 * 61 + 67 = 4154 >= 4096, which previously read undefined -> NaN.
    for (const u of [0, 0.25, 0.5, 0.99, 1]) {
      for (const v of [0, 0.25, 0.5, 0.99, 1]) {
        const val = noise(u, v, 68)
        expect(Number.isFinite(val)).toBe(true)
        expect(val).toBeGreaterThanOrEqual(0)
        expect(val).toBeLessThanOrEqual(1)
      }
    }

    // Integer-frequency tiles still wrap seamlessly at edges.
    for (const n of [12, 68]) {
      for (const t of [0.1, 0.37, 0.82]) {
        expect(noise(0, t, n)).toBeCloseTo(noise(1, t, n), 12)
        expect(noise(t, 0, n)).toBeCloseTo(noise(t, 1, n), 12)
      }
    }
  })
})

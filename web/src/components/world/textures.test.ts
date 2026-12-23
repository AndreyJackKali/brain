import { afterEach, describe, expect, it, vi } from 'vitest'
import { glyphs, signBoard, textBoard, writing } from './textures'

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
})

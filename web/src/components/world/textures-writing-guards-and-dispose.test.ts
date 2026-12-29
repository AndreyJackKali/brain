import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { glyphs, ringBoard, signBoard, textBoard, writing } from './textures'

const FONTS = { display: 'sans-serif', mono: 'monospace' }

describe('textures writing/board runtime guards, SSR fallback, and board.dispose()', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('guards non-array and malformed tuple entries in writing() and non-string text in signBoard/ringBoard', () => {
    const filled: string[] = []
    const ctx = {
      clearRect: vi.fn(),
      fillRect: vi.fn(),
      fillText: vi.fn((t: string) => { filled.push(t) }),
      strokeRect: vi.fn(),
      beginPath: vi.fn(),
      moveTo: vi.fn(),
      lineTo: vi.fn(),
      stroke: vi.fn(),
      save: vi.fn(),
      restore: vi.fn(),
      fillStyle: '',
      strokeStyle: '',
      globalAlpha: 1,
      lineWidth: 1,
      font: '',
      textAlign: 'start',
      textBaseline: 'alphabetic',
    }
    const canvases: { width: number; height: number }[] = []
    vi.stubGlobal('document', {
      createElement: vi.fn(() => {
        const c = { width: 0, height: 0, getContext: () => ctx }
        canvases.push(c)
        return c
      }),
    })

    expect(() => textBoard(null as unknown as [string, string][], FONTS)).not.toThrow()
    const b = textBoard(
      [null as unknown as [string, string], ['healthy line', '#7dffb0'], [42 as unknown as string, '#fff']],
      FONTS,
    )
    expect(filled).toEqual(['healthy line'])

    filled.length = 0
    signBoard(undefined as unknown as string, '#ff0', FONTS)
    ringBoard(null as unknown as string, FONTS)
    expect(filled.every((s) => s === '')).toBe(true)

    const texDispose = vi.spyOn(THREE.CanvasTexture.prototype, 'dispose')
    b.dispose()
    b.dispose()
    expect(texDispose).toHaveBeenCalledTimes(1)
    expect(canvases[1].width).toBe(0)
    expect(canvases[1].height).toBe(0)
    expect(() => writing(undefined as unknown as [string, string][], FONTS)(ctx as unknown as CanvasRenderingContext2D, 256, 256)).not.toThrow()
  })

  it('falls back cleanly without ReferenceError when document is undefined during SSR', () => {
    vi.stubGlobal('document', undefined)
    const g = glyphs()
    expect(g).toBeInstanceOf(THREE.Texture)
    g.dispose()

    const b = textBoard([['ssr', '#fff']], FONTS)
    expect(b.texture).toBeInstanceOf(THREE.Texture)
    expect(() => b.repaint()).not.toThrow()
    expect(() => b.dispose()).not.toThrow()
  })
})

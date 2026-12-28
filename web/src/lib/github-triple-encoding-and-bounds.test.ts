import { afterEach, describe, expect, it, vi } from 'vitest'
import { listTree, readRaw } from './github'

afterEach(() => vi.unstubAllGlobals())

describe('github multi-encoded traversal unwinding, lone-surrogate soft failure, and revalidate bounds', () => {
  it('blocks triple- and quadruple-encoded path traversal and fails soft on lone UTF-16 surrogates', async () => {
    const spy = vi.fn(async () => new Response('ok', { status: 200 }))
    vi.stubGlobal('fetch', spy)

    for (const badPath of [
      '%25252e%25252e/secrets.json',
      '%2525252e%2525252e/secrets.json',
      'stats/%25252flatest.json',
      'stats/%25255clatest.json',
      'stats/\ud800broken.json',
      'stats/\udfffbroken.json',
    ]) {
      expect(await readRaw('tiny-terminal/diary', badPath, 60), badPath).toEqual({ status: 'unavailable' })
    }
    expect(spy).not.toHaveBeenCalled()

    for (const badTreePath of ['2026/%25252e%25252e/escape.jsonl', '2026/\ud800bad.jsonl']) {
      vi.stubGlobal(
        'fetch',
        vi.fn(async () => Response.json({ tree: [{ path: badTreePath }], truncated: false })),
      )
      expect(await listTree('tiny-terminal/diary', 'receipts', 600), badTreePath).toEqual({ status: 'unavailable' })
    }
  })

  it('clamps overflowing finite revalidate values to a safe 1-year integer cap', async () => {
    const spy = vi.fn<(input: string | URL, init?: RequestInit & { next?: { revalidate: number } }) => Promise<Response>>(
      async () => new Response('ok', { status: 200 }),
    )
    vi.stubGlobal('fetch', spy)

    await readRaw('tiny-terminal/diary', 'stats/latest.json', 1e30)
    expect(spy.mock.calls[0]?.[1]?.next).toEqual({ revalidate: 31_536_000 })
  })
})

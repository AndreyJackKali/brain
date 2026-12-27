import { afterEach, describe, expect, it, vi } from 'vitest'
import { githubHeaders, listTree, readRaw } from './github'

afterEach(() => vi.unstubAllGlobals())

describe('github non-ASCII token guard, double-encoded traversal, C1/bidi controls, and sub-second revalidate', () => {
  const savedToken = process.env.GITHUB_TOKEN
  afterEach(() => {
    if (savedToken === undefined) delete process.env.GITHUB_TOKEN
    else process.env.GITHUB_TOKEN = savedToken
  })

  it('ignores GITHUB_TOKEN containing non-ASCII or Unicode format characters that break Fetch headers', () => {
    process.env.GITHUB_TOKEN = 'ghp_valid\u200bZeroWidth'
    expect(githubHeaders().authorization).toBeUndefined()
    process.env.GITHUB_TOKEN = 'ghp_nonAscii\u00e9'
    expect(githubHeaders().authorization).toBeUndefined()
    process.env.GITHUB_TOKEN = 'ghp_CleanAsciiToken_01'
    expect(githubHeaders().authorization).toBe('Bearer ghp_CleanAsciiToken_01')
  })

  it('rejects C1 controls, bidi/format characters, and double-encoded traversal in readRaw and listTree', async () => {
    const spy = vi.fn(async () => new Response('ok', { status: 200 }))
    vi.stubGlobal('fetch', spy)

    for (const badPath of [
      '%252e%252e/secrets.json',
      'stats/%255clatest.json',
      'stats/\u0085latest.json',
      'stats/\u202elatest.json',
      'stats/%E2%80%AElatest.json',
    ]) {
      expect(await readRaw('tiny-terminal/diary', badPath, 60), badPath).toEqual({ status: 'unavailable' })
    }
    expect(spy).not.toHaveBeenCalled()

    vi.stubGlobal(
      'fetch',
      vi.fn(async () => Response.json({ tree: [{ path: '2026/%252e%252e/escape.jsonl' }], truncated: false })),
    )
    expect(await listTree('tiny-terminal/diary', 'receipts', 600)).toEqual({ status: 'unavailable' })
  })

  it('floors fractional revalidate seconds and uses no-store for sub-second positive fractions', async () => {
    const spy = vi.fn<(input: string | URL, init?: RequestInit & { next?: { revalidate: number } }) => Promise<Response>>(
      async () => new Response('ok', { status: 200 }),
    )
    vi.stubGlobal('fetch', spy)

    await readRaw('tiny-terminal/diary', 'stats/latest.json', 0.4)
    expect(spy.mock.calls[0]?.[1]?.cache).toBe('no-store')

    await readRaw('tiny-terminal/diary', 'stats/latest.json', 12.9)
    expect(spy.mock.calls[1]?.[1]?.next).toEqual({ revalidate: 12 })
  })
})

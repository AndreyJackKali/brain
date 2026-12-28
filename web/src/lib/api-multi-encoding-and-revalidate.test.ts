import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiUrl, readApi } from './api'

const saved = { api: process.env.MIND_API_URL, feed: process.env.MIND_FEED_URL }

afterEach(() => {
  vi.unstubAllGlobals()
  if (saved.api === undefined) delete process.env.MIND_API_URL
  else process.env.MIND_API_URL = saved.api
  if (saved.feed === undefined) delete process.env.MIND_FEED_URL
  else process.env.MIND_FEED_URL = saved.feed
})

describe('apiUrl multi-encoded traversal, lone-surrogate, and query control guards', () => {
  it('blocks double- and triple-encoded traversal, encoded slashes, and lone surrogates in base and request paths', () => {
    delete process.env.MIND_FEED_URL
    process.env.MIND_API_URL = 'https://bot.example.com/v1'

    for (const badPath of [
      '/%252e%252e/admin',
      '/%25252e%2525252e/admin',
      '/mind/%252fadmin',
      '/mind/%255cadmin',
      '/mind/%2500tail',
      '/mind/%25c2%2585',
      '/mind/%25e2%2580%25ae',
      '/mind/\ud800broken',
      '/mind?cursor=\udfff',
      '/mind?q=%00',
      '/mind?q=%2500',
      '/mind#frag%c2%85',
    ]) {
      expect(apiUrl(badPath), JSON.stringify(badPath)).toBeUndefined()
    }

    for (const badBase of [
      'https://bot.example.com/%252e%252e/v1',
      'https://bot.example.com/api/%252fescape',
      'https://bot.example.com/api/\ud800bad',
    ]) {
      process.env.MIND_API_URL = badBase
      expect(apiUrl('/mind'), JSON.stringify(badBase)).toBeUndefined()
    }

    process.env.MIND_API_URL = 'https://bot.example.com/v1'
    expect(apiUrl('/ledger?limit=20&cursor=abc_123')).toBe('https://bot.example.com/v1/ledger?limit=20&cursor=abc_123')
  })

  it('normalizes sub-second and fractional revalidate values and caps overflowing finite durations', async () => {
    process.env.MIND_API_URL = 'https://bot.example.com'
    const spy = vi.fn<(url: string, init?: RequestInit & { next?: { revalidate?: number } }) => Promise<Response>>(
      async () => Response.json({ ok: true }),
    )
    vi.stubGlobal('fetch', spy)

    await readApi<{ ok: boolean }>('/mind', { revalidate: 0.4 })
    expect(spy.mock.calls[0]?.[1]?.cache).toBe('no-store')
    expect(spy.mock.calls[0]?.[1]?.next).toBeUndefined()

    await readApi<{ ok: boolean }>('/mind', { revalidate: 14.9 })
    expect(spy.mock.calls[1]?.[1]?.next).toEqual({ revalidate: 14 })

    await readApi<{ ok: boolean }>('/mind', { revalidate: 1e30 })
    expect(spy.mock.calls[2]?.[1]?.next).toEqual({ revalidate: 31_536_000 })
  })
})

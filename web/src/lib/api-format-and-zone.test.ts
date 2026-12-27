import { afterEach, describe, expect, it } from 'vitest'
import { apiUrl } from './api'

const saved = { api: process.env.MIND_API_URL, feed: process.env.MIND_FEED_URL }

afterEach(() => {
  if (saved.api === undefined) delete process.env.MIND_API_URL
  else process.env.MIND_API_URL = saved.api
  if (saved.feed === undefined) delete process.env.MIND_FEED_URL
  else process.env.MIND_FEED_URL = saved.feed
})

describe('apiUrl Unicode format/C1 control and IPv6 zone guards', () => {
  it('refuses C1 controls, zero-width or bidi format chars, and percent-encoded C1/format chars in base or path', () => {
    delete process.env.MIND_FEED_URL
    process.env.MIND_API_URL = 'https://bot.example.com'
    for (const badPath of [
      '/mind\u0085',
      '/mind\u200b',
      '/mind\u202e',
      '/mind\u2060',
      '/mind/%c2%85',
      '/mind/%e2%80%8b',
    ]) {
      expect(apiUrl(badPath), JSON.stringify(badPath)).toBeUndefined()
    }

    for (const badBase of [
      'https://bot.example.com/api\u0085',
      'https://bot.example.com/api\u200b',
      'https://[fe80::1%25eth0]',
      'http://[::1%25lo]:8080',
    ]) {
      process.env.MIND_API_URL = badBase
      expect(apiUrl('/mind'), badBase).toBeUndefined()
    }
  })
})

import { afterEach, describe, expect, it, vi } from "vitest"
import { apiUrl, readApi } from "./api"

const saved = { api: process.env.MIND_API_URL, feed: process.env.MIND_FEED_URL }

afterEach(() => {
  vi.unstubAllGlobals()
  if (saved.api === undefined) delete process.env.MIND_API_URL
  else process.env.MIND_API_URL = saved.api
  if (saved.feed === undefined) delete process.env.MIND_FEED_URL
  else process.env.MIND_FEED_URL = saved.feed
})

describe("apiUrl", () => {
  it("falls back to MIND_FEED_URL when MIND_API_URL is blank and strips /mind and extra slashes", () => {
    process.env.MIND_API_URL = "   "
    process.env.MIND_FEED_URL = "https://bot.example.com/prefix/mind///"
    expect(apiUrl("/ledger")).toBe("https://bot.example.com/prefix/ledger")
    expect(apiUrl("ledger")).toBe("https://bot.example.com/prefix/ledger")
  })

  it("strips multiple trailing slashes from MIND_API_URL", () => {
    process.env.MIND_API_URL = "https://bot.example.com///"
    delete process.env.MIND_FEED_URL
    expect(apiUrl("/mind")).toBe("https://bot.example.com/mind")
  })

  it("refuses non-http schemes, malformed URLs, credentials, traversal bases, and query or fragment parts on the base", () => {
    delete process.env.MIND_FEED_URL
    for (const bad of [
      "file:///etc/passwd",
      "ftp://bot.example.com",
      "javascript:alert(1)",
      "not a url",
      "https://bot.example.com/api?x=1",
      "https://bot.example.com/api#frag",
      "https://user:secret@bot.example.com",
      "https://user@bot.example.com",
      "https://@bot.example.com",
      "https://bot.example.com/a//b",
      "https://bot.example.com/a/%2e%2e/b",
      "https://bot.example.com\\evil",
    ]) {
      process.env.MIND_API_URL = bad
      expect(apiUrl("/ledger"), bad).toBeUndefined()
    }
  })

  it("refuses protocol-relative, scheme-prefixed, traversal, backslash, or control-char request paths while allowing query strings", () => {
    process.env.MIND_API_URL = "https://bot.example.com/api"
    delete process.env.MIND_FEED_URL
    expect(apiUrl("/ledger?limit=1")).toBe("https://bot.example.com/api/ledger?limit=1")
    for (const badPath of [
      "//evil.example/mind",
      "https://evil.example/mind",
      "/../admin",
      "../admin",
      "/%2e%2e/admin",
      "/mind//extra",
      "/mind\\extra",
      "/mind\n",
      "/mind with space",
    ]) {
      expect(apiUrl(badPath), badPath).toBeUndefined()
    }
  })
})

describe("readApi revalidate safety", () => {
  it("uses cache no-store for zero or negative revalidate and defaults non-finite revalidate to 60", async () => {
    process.env.MIND_API_URL = "https://bot.example.com"
    const spy = vi.fn<(url: string, init?: RequestInit & { next?: { revalidate?: number } }) => Promise<Response>>(
      async () => Response.json({ ok: true }),
    )
    vi.stubGlobal("fetch", spy)

    expect(await readApi<{ ok: boolean }>("/mind", { revalidate: -5 })).toEqual({ ok: true })
    expect(spy.mock.calls[0][1]?.cache).toBe("no-store")
    expect(spy.mock.calls[0][1]?.next).toBeUndefined()

    expect(await readApi<{ ok: boolean }>("/mind", { revalidate: Number.NaN })).toEqual({ ok: true })
    expect(spy.mock.calls[1][1]?.next).toEqual({ revalidate: 60 })
  })
})

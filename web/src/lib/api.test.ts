import { afterEach, describe, expect, it } from "vitest"
import { apiUrl } from "./api"

const saved = { api: process.env.MIND_API_URL, feed: process.env.MIND_FEED_URL }

afterEach(() => {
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

  it("refuses non-http schemes, malformed URLs, and query or fragment parts on the base", () => {
    delete process.env.MIND_FEED_URL
    for (const bad of [
      "file:///etc/passwd",
      "ftp://bot.example.com",
      "javascript:alert(1)",
      "not a url",
      "https://bot.example.com/api?x=1",
      "https://bot.example.com/api#frag",
    ]) {
      process.env.MIND_API_URL = bad
      expect(apiUrl("/ledger"), bad).toBeUndefined()
    }
  })
})

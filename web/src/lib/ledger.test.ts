import { afterEach, describe, expect, it, vi } from "vitest"
import { compactTokens, countingSince, lastCall, loadLedger, loadTotals, zeroTokens, type Totals } from "./ledger"
import { loadMind } from "./mind"

const saved = { api: process.env.MIND_API_URL, feed: process.env.MIND_FEED_URL }

afterEach(() => {
  vi.unstubAllGlobals()
  process.env.MIND_API_URL = saved.api
  process.env.MIND_FEED_URL = saved.feed
  if (saved.api === undefined) delete process.env.MIND_API_URL
  if (saved.feed === undefined) delete process.env.MIND_FEED_URL
})

function unset() {
  delete process.env.MIND_API_URL
  delete process.env.MIND_FEED_URL
}

describe("token totals when the ledger API is unreachable", () => {
  it("loadTotals reports no totals, never zeros, when MIND_API_URL is unset", async () => {
    unset()
    const result = await loadTotals()
    expect(result.source).toBe("unavailable")
    expect(result.totals).toBeUndefined()
  })

  it("loadTotals reports no totals when the API refuses the connection", async () => {
    process.env.MIND_API_URL = "http://127.0.0.1:9"
    const result = await loadTotals()
    expect(result.source).toBe("unavailable")
    expect(result.totals).toBeUndefined()
  })

  it("loadLedger reports no totals and no rows when unreachable", async () => {
    unset()
    const feed = await loadLedger()
    expect(feed.source).toBe("unavailable")
    expect(feed.totals).toBeUndefined()
    expect(feed.entries).toEqual([])
  })

  it("loadMind reports no totals when unreachable", async () => {
    unset()
    const feed = await loadMind()
    expect(feed.source).toBe("unavailable")
    expect(feed.totals).toBeUndefined()
  })
})

describe("ledger formatting, timestamps, and totals validation", () => {
  it("orders countingSince and lastCall chronologically across timezone offsets and ignores invalid dates", () => {
    const totals: Totals = {
      lanes: {
        mascot: { calls: 1, tokens: zeroTokens(), first: "2026-12-01T01:00:00+02:00", last: "2026-12-01T01:00:00+02:00" },
        brain: { calls: 1, tokens: zeroTokens(), first: "2026-12-01T00:30:00Z", last: "2026-12-01T00:30:00Z" },
      },
      sources: {},
    }
    expect(countingSince(totals)).toBe("2026-12-01T01:00:00+02:00")
    expect(lastCall(totals)).toBe("2026-12-01T00:30:00Z")

    const badDates: Totals = {
      lanes: {
        mascot: { calls: 1, tokens: zeroTokens(), first: "not-a-date", last: "not-a-date" },
        brain: { calls: 1, tokens: zeroTokens(), first: "2026-12-01T00:30:00Z", last: "2026-12-01T00:30:00Z" },
      },
      sources: {},
    }
    expect(countingSince(badDates)).toBe("2026-12-01T00:30:00Z")
    expect(lastCall(badDates)).toBe("2026-12-01T00:30:00Z")
  })

  it("handles rounding boundaries, negatives, and non-finite inputs in compactTokens", () => {
    expect(compactTokens(999_999)).toBe("1.0M")
    expect(compactTokens(999_500)).toBe("1.0M")
    expect(compactTokens(999_999_999)).toBe("1.00B")
    expect(compactTokens(999_950_000)).toBe("1.00B")
    expect(compactTokens(-1_500_000)).toBe("-1.5M")
    expect(compactTokens(-12_400)).toBe("-12k")
    expect(compactTokens(Number.NaN)).toBe("—")
    expect(compactTokens(Number.POSITIVE_INFINITY)).toBe("—")
  })

  it("rejects malformed totals payloads in loadTotals and loadLedger instead of accepting empty objects", async () => {
    process.env.MIND_API_URL = "https://bot.example.com"
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ generatedAt: "2026-12-01T00:00:00Z", totals: {}, entries: [] })))
    expect((await loadTotals()).source).toBe("unavailable")
    expect((await loadLedger()).source).toBe("unavailable")
  })
})

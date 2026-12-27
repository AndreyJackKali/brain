import { afterEach, describe, expect, it, vi } from "vitest"
import { zeroTokens } from "./ledger"
import { loadMind } from "./mind"

const savedApi = process.env.MIND_API_URL

afterEach(() => {
  vi.unstubAllGlobals()
  if (savedApi === undefined) delete process.env.MIND_API_URL
  else process.env.MIND_API_URL = savedApi
})

const BASE_STATUS = { mode: "langgraph" as const, dryRun: false, model: "test-model", queue: { pending: 1, done: 2, failed: 0 } }
const VALID_REFLECTION = {
  id: "ref-1",
  at: "2026-12-23T00:00:00Z",
  trigger: "mention",
  incoming: "gm",
  tone: "friendly",
  recalled: ["a regular"],
  tools: [{ name: "stats", result: "ok" }],
  thinking: "say gm back",
  said: "gm.",
  declined: [],
  outcome: "posted",
}

describe("loadMind payload validation", () => {
  it("falls back to unavailable when /mind omits status, queue, generatedAt, or carries fractional queue counts or blank model", async () => {
    process.env.MIND_API_URL = "https://bot.example.com"
    for (const payload of [
      { reflections: [] },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { mode: "langgraph", dryRun: false, model: "m" } },
      { generatedAt: "bad-date", reflections: [], status: BASE_STATUS },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { ...BASE_STATUS, mode: "unknown" } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { ...BASE_STATUS, dryRun: "false" } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { ...BASE_STATUS, model: 123 } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { ...BASE_STATUS, model: "   " } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { ...BASE_STATUS, queue: { pending: 0, done: 0 } } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { ...BASE_STATUS, queue: { pending: -1, done: 0, failed: 0 } } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { ...BASE_STATUS, queue: { pending: 1.5, done: 0, failed: 0 } } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { ...BASE_STATUS, queue: { pending: 0, done: "2", failed: 0 } } },
    ]) {
      vi.stubGlobal("fetch", vi.fn(async () => Response.json(payload)))
      const feed = await loadMind()
      expect(feed.source).toBe("unavailable")
      expect(feed.reflections).toEqual([])
      expect(feed.status.queue).toEqual({ pending: 0, done: 0, failed: 0 })
    }
  })

  it("rejects malformed optional totals or malformed reflection items instead of crashing downstream readers", async () => {
    process.env.MIND_API_URL = "https://bot.example.com"
    for (const bad of [
      { generatedAt: "2026-12-23T00:00:00Z", status: BASE_STATUS, totals: {}, reflections: [] },
      { generatedAt: "2026-12-23T00:00:00Z", status: BASE_STATUS, totals: null, reflections: [] },
      { generatedAt: "2026-12-23T00:00:00Z", status: BASE_STATUS, reflections: [null] },
      { generatedAt: "2026-12-23T00:00:00Z", status: BASE_STATUS, reflections: [{ ...VALID_REFLECTION, trigger: "bogus" }] },
      { generatedAt: "2026-12-23T00:00:00Z", status: BASE_STATUS, reflections: [{ ...VALID_REFLECTION, tone: "angry" }] },
      { generatedAt: "2026-12-23T00:00:00Z", status: BASE_STATUS, reflections: [{ ...VALID_REFLECTION, outcome: "exploded" }] },
      { generatedAt: "2026-12-23T00:00:00Z", status: BASE_STATUS, reflections: [{ ...VALID_REFLECTION, at: "not-a-date" }] },
      { generatedAt: "2026-12-23T00:00:00Z", status: BASE_STATUS, reflections: [{ ...VALID_REFLECTION, recalled: "not-array" }] },
      { generatedAt: "2026-12-23T00:00:00Z", status: BASE_STATUS, reflections: [{ ...VALID_REFLECTION, tools: [{ name: "" }] }] },
    ]) {
      vi.stubGlobal("fetch", vi.fn(async () => Response.json(bad)))
      const feed = await loadMind()
      expect(feed.source).toBe("unavailable")
    }
  })

  it("accepts a well-formed live /mind payload with reflections and valid optional totals", async () => {
    process.env.MIND_API_URL = "https://bot.example.com"
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({
      generatedAt: "2026-12-23T00:00:00Z",
      status: BASE_STATUS,
      totals: {
        lanes: {
          mascot: { calls: 1, tokens: zeroTokens() },
          brain: { calls: 0, tokens: zeroTokens() },
        },
        sources: {},
      },
      reflections: [VALID_REFLECTION],
    })))
    const feed = await loadMind()
    expect(feed.source).toBe("live")
    expect(feed.status.model).toBe("test-model")
    expect(feed.status.queue.done).toBe(2)
    expect(feed.reflections).toHaveLength(1)
    expect(feed.totals?.lanes.mascot.calls).toBe(1)
  })
})

import { afterEach, describe, expect, it, vi } from "vitest"
import { loadMind } from "./mind"

const savedApi = process.env.MIND_API_URL

afterEach(() => {
  vi.unstubAllGlobals()
  if (savedApi === undefined) delete process.env.MIND_API_URL
  else process.env.MIND_API_URL = savedApi
})

describe("loadMind payload validation", () => {
  it("falls back to unavailable when /mind omits status, queue, or generatedAt", async () => {
    process.env.MIND_API_URL = "https://bot.example.com"
    for (const payload of [
      { reflections: [] },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { mode: "langgraph", dryRun: false, model: "m" } },
      { generatedAt: "bad-date", reflections: [], status: { mode: "langgraph", dryRun: false, model: "m", queue: { pending: 0, done: 0, failed: 0 } } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { mode: "unknown", dryRun: false, model: "m", queue: { pending: 0, done: 0, failed: 0 } } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { mode: "langgraph", dryRun: "false", model: "m", queue: { pending: 0, done: 0, failed: 0 } } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { mode: "langgraph", dryRun: false, model: 123, queue: { pending: 0, done: 0, failed: 0 } } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { mode: "langgraph", dryRun: false, model: "m", queue: { pending: 0, done: 0 } } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { mode: "langgraph", dryRun: false, model: "m", queue: { pending: -1, done: 0, failed: 0 } } },
      { generatedAt: "2026-12-23T00:00:00Z", reflections: [], status: { mode: "langgraph", dryRun: false, model: "m", queue: { pending: 0, done: "2", failed: 0 } } },
    ]) {
      vi.stubGlobal("fetch", vi.fn(async () => Response.json(payload)))
      const feed = await loadMind()
      expect(feed.source).toBe("unavailable")
      expect(feed.reflections).toEqual([])
      expect(feed.status.queue).toEqual({ pending: 0, done: 0, failed: 0 })
    }
  })

  it("accepts a well-formed live /mind payload", async () => {
    process.env.MIND_API_URL = "https://bot.example.com"
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({
      generatedAt: "2026-12-23T00:00:00Z",
      status: { mode: "langgraph", dryRun: false, model: "test-model", queue: { pending: 1, done: 2, failed: 0 } },
      reflections: [],
    })))
    const feed = await loadMind()
    expect(feed.source).toBe("live")
    expect(feed.status.model).toBe("test-model")
    expect(feed.status.queue.done).toBe(2)
  })
})

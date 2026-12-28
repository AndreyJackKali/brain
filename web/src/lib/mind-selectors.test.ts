import { describe, expect, it } from "vitest"
import type { MindFeed, Reflection } from "./mind"
import {
  MIND_OUTCOMES,
  MIND_TONES,
  MIND_TRIGGERS,
  indexMindReflections,
  normalizeMindOutcome,
  normalizeMindTone,
  normalizeMindTrigger,
  selectReflectionsByTrigger,
  tallyMindOutcomes,
  tallyMindToolCalls,
} from "./mind-selectors"

function makeReflection(overrides: Partial<Reflection> = {}): Reflection {
  return {
    id: "turn-1",
    at: "2026-12-27T20:00:00Z",
    trigger: "mention",
    incoming: "how does your guard work?",
    tone: "friendly",
    recalled: ["builder"],
    tools: [{ name: "hands/guard", result: "ok" }],
    thinking: "answer directly",
    said: "every word goes past the guard first",
    declined: [],
    outcome: "posted",
    ...overrides,
  }
}

describe("MindFeed null-prototype reflection indexer and selectors", () => {
  it("indexes reflections, outcomes, and tool frequencies on live feeds", () => {
    expect(Object.isFrozen(MIND_TRIGGERS)).toBe(true)
    expect(Object.isFrozen(MIND_TONES)).toBe(true)
    expect(Object.isFrozen(MIND_OUTCOMES)).toBe(true)

    const feed: MindFeed = {
      source: "live",
      generatedAt: "2026-12-27T20:10:00Z",
      status: { mode: "langgraph", dryRun: false, model: "teeny-v1", queue: { pending: 0, done: 2, failed: 0 } },
      reflections: [
        makeReflection({ id: "turn-1", trigger: "mention", outcome: "posted" }),
        makeReflection({
          id: "turn-2",
          trigger: "task",
          outcome: "held",
          tools: [
            { name: "hands/guard", result: "held" },
            { name: "hands/gh", result: "pr #4459" },
          ],
        }),
      ],
    }

    const byId = indexMindReflections(feed)
    expect(Object.getPrototypeOf(byId)).toBeNull()
    expect(Object.isFrozen(byId)).toBe(true)
    expect(byId["turn-2"]?.outcome).toBe("held")

    const mentions = selectReflectionsByTrigger(feed, " MENTION ")
    expect(mentions).toHaveLength(1)
    expect(mentions[0]?.id).toBe("turn-1")

    const outcomes = tallyMindOutcomes(feed)
    expect(outcomes).toBeDefined()
    expect(Object.getPrototypeOf(outcomes)).toBeNull()
    expect(outcomes?.posted).toBe(1)
    expect(outcomes?.held).toBe(1)
    expect(outcomes?.failed).toBe(0)

    const tools = tallyMindToolCalls(feed)
    expect(Object.getPrototypeOf(tools)).toBeNull()
    expect(tools?.["hands/guard"]).toBe(2)
    expect(tools?.["hands/gh"]).toBe(1)
  })

  it("returns undefined tallies on unavailable feeds and rejects prototype or control keys", () => {
    const unavailable: MindFeed = {
      source: "unavailable",
      generatedAt: "2026-12-27T20:10:00Z",
      status: { mode: "langgraph", dryRun: false, model: "—", queue: { pending: 0, done: 0, failed: 0 } },
      reflections: [],
    }
    expect(tallyMindOutcomes(unavailable)).toBeUndefined()
    expect(tallyMindToolCalls(unavailable)).toBeUndefined()

    for (const bad of ["__proto__", "constructor", "mention\u200b", "unknown", "", null]) {
      expect(normalizeMindTrigger(bad)).toBeNull()
      expect(normalizeMindTone(bad)).toBeNull()
      expect(normalizeMindOutcome(bad)).toBeNull()
    }

    const poisoned: MindFeed = {
      ...unavailable,
      source: "live",
      reflections: [
        makeReflection({ id: "__proto__" }),
        makeReflection({
          id: "turn-ok",
          tools: [
            { name: "__proto__", result: "x" },
            { name: "hands/x\u0000", result: "x" },
            { name: "hands/x", result: "ok" },
          ],
        }),
      ],
    }
    const idx = indexMindReflections(poisoned)
    expect(Object.keys(idx)).toEqual(["turn-ok"])
    const toolTally = tallyMindToolCalls(poisoned)
    expect(Object.keys(toolTally ?? {})).toEqual(["hands/x"])
  })
})

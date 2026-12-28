import { describe, expect, it } from "vitest"
import {
  STAT_SOURCES,
  indexSnapshotStats,
  normalizeStatMetric,
  normalizeStatSource,
  parseStats,
  selectStatMetric,
} from "./stats-selectors"

describe("Stats null-prototype selectors and snapshot indexer", () => {
  it("indexes allowed metrics without inventing zeros for missing fields", () => {
    expect(Object.isFrozen(STAT_SOURCES)).toBe(true)
    const snap = parseStats(
      JSON.stringify({
        date: "2026-12-27",
        x: { followers: 420, posts: 0 },
        moltbook: { karma: 88 },
        github: { stars: 19 },
      })
    )
    expect(snap).toBeDefined()

    const indexed = indexSnapshotStats(snap)
    expect(Object.getPrototypeOf(indexed)).toBeNull()
    expect(Object.getPrototypeOf(indexed.x)).toBeNull()
    expect(Object.isFrozen(indexed.x)).toBe(true)

    expect(selectStatMetric(snap, "  X ", " FOLLOWERS ")).toBe(420)
    expect(Object.is(selectStatMetric(snap, "x", "posts"), 0)).toBe(true)
    expect(selectStatMetric(snap, "x", "following")).toBeUndefined()
    expect(selectStatMetric(snap, "github", "public_repos")).toBeUndefined()
  })

  it("normalizes -0 and rejects prototype keys, unknown metrics, negative numbers, and controls", () => {
    const forged: { date: string; stats: { source: "x"; metric: string; value: number }[] } = {
      date: "2026-12-27",
      stats: [
        { source: "x", metric: "followers", value: -0 },
        { source: "x", metric: "following", value: -5 },
        { source: "x", metric: "posts", value: Number.NaN },
        { source: "x", metric: "__proto__", value: 10 },
      ],
    }

    const val = selectStatMetric(forged, "x", "followers")
    expect(Object.is(val, 0)).toBe(true)
    expect(selectStatMetric(forged, "x", "following")).toBeUndefined()
    expect(selectStatMetric(forged, "x", "posts")).toBeUndefined()

    for (const bad of ["__proto__", "constructor", "toString", "x\u200b", "github\u0000", "", null]) {
      expect(normalizeStatSource(bad)).toBeNull()
      expect(normalizeStatMetric("x", bad)).toBeNull()
    }
    expect(normalizeStatMetric("github", "karma")).toBeNull()
  })
})

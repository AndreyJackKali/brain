import { describe, expect, it } from "vitest"
import type { HomeSnapshot } from "./snapshot"
import {
  SNAPSHOT_SURFACES,
  normalizeSnapshotSurface,
  selectSnapshotSurfaceStatus,
  snapshotAgeMs,
  summarizeSnapshotHealth,
} from "./snapshot-selectors"

describe("HomeSnapshot health summary and strict UTC freshness selectors", () => {
  const validLive: HomeSnapshot = {
    generatedAt: "2026-12-27T20:00:00Z",
    receipts: {
      source: "live",
      url: "https://github.com/tiny-terminal/diary/tree/main/receipts",
      head: 512,
      latest: [{ seq: 512, at: "2026-12-27T19:55:00Z", kind: "github.open-pr" }],
      tally: [{ kind: "github.open-pr", count: 512 }],
    },
    stats: {
      source: "live",
      url: "https://github.com/tiny-terminal/diary/tree/main/stats",
      date: "2026-12-27",
      stats: [{ source: "github", metric: "stars", value: 42 }],
    },
  }

  it("summarizes live snapshots into frozen null-prototype records with exact age and staleness", () => {
    expect(Object.isFrozen(SNAPSHOT_SURFACES)).toBe(true)

    const nowMs = Date.parse("2026-12-27T20:30:00Z")
    const summary = summarizeSnapshotHealth(validLive, { nowMs, maxAgeMs: 3_600_000 })
    expect(Object.getPrototypeOf(summary)).toBeNull()
    expect(Object.isFrozen(summary)).toBe(true)
    expect(summary.valid).toBe(true)
    expect(summary.fullyLive).toBe(true)
    expect(summary.headSeq).toBe(512)
    expect(summary.statsDate).toBe("2026-12-27")
    expect(summary.ageMs).toBe(1_800_000)
    expect(summary.isStale).toBe(false)

    expect(selectSnapshotSurfaceStatus(validLive, " RECEIPTS ")).toBe("live")
    expect(selectSnapshotSurfaceStatus(validLive, "Stats")).toBe("live")
  })

  it("omits headSeq when unavailable and rejects clock skew, malformed payloads, and prototype keys", () => {
    const partial: HomeSnapshot = {
      generatedAt: "2026-12-27T20:00:00Z",
      receipts: {
        source: "unavailable",
        url: "https://github.com/tiny-terminal/diary/tree/main/receipts",
        latest: [],
        tally: [],
      },
      stats: {
        source: "missing",
        url: "https://github.com/tiny-terminal/diary/tree/main/stats",
      },
    }
    const partialSummary = summarizeSnapshotHealth(partial, {
      nowMs: Date.parse("2026-12-27T22:00:01Z"),
      maxAgeMs: 3_600_000,
    })
    expect(partialSummary.valid).toBe(true)
    expect(partialSummary.fullyLive).toBe(false)
    expect(partialSummary.headSeq).toBeUndefined()
    expect(partialSummary.isStale).toBe(true)

    expect(snapshotAgeMs(validLive, Date.parse("2026-12-27T19:59:59Z"))).toBeUndefined()
    expect(snapshotAgeMs(validLive, Number.NaN)).toBeUndefined()

    const malformed = summarizeSnapshotHealth({ generatedAt: "2026-02-30T00:00:00Z" })
    expect(malformed.valid).toBe(false)
    expect(malformed.headSeq).toBeUndefined()

    for (const bad of ["__proto__", "constructor", "receipts\u200b", "other", "", null]) {
      expect(normalizeSnapshotSurface(bad)).toBeNull()
      expect(selectSnapshotSurfaceStatus(validLive, bad)).toBeUndefined()
    }
  })
})

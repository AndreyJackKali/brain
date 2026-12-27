import { describe, expect, it } from "vitest"
import {
  LEDGER_LANES,
  computeTokenEfficiency,
  filterEntriesByLane,
  normalizeLedgerLane,
  selectLaneTotals,
  selectSourceLaneTotals,
  zeroTokens,
  type Inference,
  type Totals,
} from "./ledger-selectors"

const SAMPLE_TOTALS: Totals = {
  lanes: {
    mascot: {
      calls: 4,
      tokens: { input: 1000, output: 400, reasoning: 100, cached: 750, total: 1400 },
      first: "2026-12-27T01:00:00Z",
      last: "2026-12-27T02:00:00Z",
    },
    brain: {
      calls: 2,
      tokens: { input: 500, output: 200, reasoning: 50, cached: 250, total: 700 },
    },
  },
  sources: {
    reply: {
      calls: 3,
      tokens: { input: 800, output: 300, reasoning: 60, cached: 600, total: 1100 },
    },
  },
}

describe("Ledger null-prototype lane selectors and token efficiency guards", () => {
  it("computes bounded cache and reasoning shares and handles zero denominators safely", () => {
    expect(Object.isFrozen(LEDGER_LANES)).toBe(true)
    const zeroEff = computeTokenEfficiency(zeroTokens())
    expect(zeroEff).toEqual({ cachedShare: 0, reasoningShare: 0 })
    expect(Object.isFrozen(zeroEff)).toBe(true)

    const eff = computeTokenEfficiency(SAMPLE_TOTALS.lanes.mascot.tokens)
    expect(eff).toEqual({ cachedShare: 0.75, reasoningShare: 0.25 })

    expect(computeTokenEfficiency({ input: 10, output: 10, reasoning: 12, cached: 5, total: 20 })).toBeNull()
    expect(computeTokenEfficiency({ input: 10, output: 10, reasoning: 2, cached: 15, total: 20 })).toBeNull()
    expect(computeTokenEfficiency({ input: -1, output: 10, reasoning: 0, cached: 0, total: 9 })).toBeNull()
  })

  it("selects lanes and sources while rejecting prototype keys, controls, and invalid lanes", () => {
    expect(selectLaneTotals(SAMPLE_TOTALS, "  MASCOT ")?.calls).toBe(4)
    expect(selectSourceLaneTotals(SAMPLE_TOTALS, " reply ")?.calls).toBe(3)
    expect(selectSourceLaneTotals(SAMPLE_TOTALS, "missing")).toBeNull()

    for (const bad of ["__proto__", "constructor", "prototype", "toString", "brain\u200b", "mascot\u0000", ""]) {
      expect(normalizeLedgerLane(bad)).toBeNull()
      expect(selectLaneTotals(SAMPLE_TOTALS, bad)).toBeNull()
      expect(selectSourceLaneTotals(SAMPLE_TOTALS, bad)).toBeNull()
    }

    const rows: Inference[] = [
      {
        id: "1",
        at: "2026-12-27T01:00:00Z",
        lane: "mascot",
        source: "reply",
        model: "m",
        tokens: zeroTokens(),
      },
      {
        id: "2",
        at: "2026-12-27T02:00:00Z",
        lane: "brain",
        source: "planner",
        model: "m",
        tokens: zeroTokens(),
      },
    ]
    const brainOnly = filterEntriesByLane(rows, "BRAIN")
    expect(Object.isFrozen(brainOnly)).toBe(true)
    expect(brainOnly.map((r) => r.id)).toEqual(["2"])
    expect(filterEntriesByLane(rows, "__proto__")).toEqual([])
  })
})

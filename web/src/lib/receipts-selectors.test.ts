import { describe, expect, it } from "vitest"
import {
  KNOWN_RECEIPT_KINDS,
  RECEIPT_FAMILIES,
  assemble,
  indexLatestReceiptsBySeq,
  indexReceiptTally,
  normalizeReceiptFamily,
  normalizeReceiptKind,
  selectReceiptFamilyCount,
  selectReceiptKindCount,
  selectReceiptKindShare,
} from "./receipts-selectors"
import type { Receipts } from "./receipts"

describe("Receipts null-prototype selectors and sequence indexer", () => {
  it("indexes live tallies and sequences without synthetic zeros on unavailable feeds", () => {
    expect(Object.isFrozen(KNOWN_RECEIPT_KINDS)).toBe(true)
    expect(Object.isFrozen(RECEIPT_FAMILIES)).toBe(true)

    const file = [
      JSON.stringify({ seq: 1, at: "2026-12-27T10:00:00Z", kind: "github.open-pr", ref: { repo: "a/b", number: 4 } }),
      JSON.stringify({ seq: 2, at: "2026-12-27T10:05:00Z", kind: "github.push", ref: { repo: "a/b", sha: "abcdef1" } }),
      JSON.stringify({ seq: 3, at: "2026-12-27T10:10:00Z", kind: "x.reply", ref: { id: "12345" } }),
      JSON.stringify({ seq: 4, at: "2026-12-27T10:15:00Z", kind: "x.reply", ref: { id: "12346" } }),
    ].join("\n")

    const live: Receipts = {
      source: "live",
      url: "https://github.com/tiny-terminal/diary/tree/main/receipts",
      ...assemble(4, [file], 5),
    }

    const tally = indexReceiptTally(live)
    expect(tally).toBeDefined()
    expect(Object.getPrototypeOf(tally)).toBeNull()
    expect(Object.isFrozen(tally)).toBe(true)
    expect(selectReceiptKindCount(live, " X.REPLY ")).toBe(2)
    expect(selectReceiptKindCount(live, "wallet.paid")).toBe(0)
    expect(selectReceiptFamilyCount(live, "GITHUB")).toBe(2)
    expect(selectReceiptKindShare(live, "x.reply")).toBe(0.5)

    const bySeq = indexLatestReceiptsBySeq(live)
    expect(Object.getPrototypeOf(bySeq)).toBeNull()
    expect(bySeq["4"]?.kind).toBe("x.reply")

    const unavailable: Receipts = {
      source: "unavailable",
      url: "https://github.com/tiny-terminal/diary/tree/main/receipts",
      latest: [],
      tally: [],
    }
    expect(indexReceiptTally(unavailable)).toBeUndefined()
    expect(selectReceiptKindCount(unavailable, "x.reply")).toBeUndefined()
    expect(selectReceiptFamilyCount(unavailable, "x")).toBeUndefined()
  })

  it("rejects prototype keys, control characters, negative counts, and out-of-range sequences", () => {
    for (const bad of ["__proto__", "constructor", "toString", "x.reply\u200b", "x", "", null]) {
      expect(normalizeReceiptKind(bad)).toBeNull()
    }
    for (const badFam of ["__proto__", "unknown", "x\u0000", "", 42]) {
      expect(normalizeReceiptFamily(badFam)).toBeNull()
    }

    const forged: Receipts = {
      source: "live",
      url: "https://github.com/tiny-terminal/diary/tree/main/receipts",
      head: 2,
      latest: [
        { seq: 99, at: "2026-12-27T10:00:00Z", kind: "x.post" },
        { seq: 2, at: "2026-12-27T10:00:00Z", kind: "x.post" },
      ],
      tally: [
        { kind: "x.post", count: -0 },
        { kind: "x.reply", count: -3 },
        { kind: "__proto__", count: 5 },
      ],
    }

    const val = selectReceiptKindCount(forged, "x.post")
    expect(Object.is(val, 0)).toBe(true)
    expect(selectReceiptKindCount(forged, "x.reply")).toBe(0)
    expect(Object.is(selectReceiptKindShare(forged, "x.post"), 0)).toBe(true)
    const seqMap = indexLatestReceiptsBySeq(forged)
    expect(seqMap["99"]).toBeUndefined()
    expect(seqMap["2"]?.seq).toBe(2)
  })
})

import { describe, expect, it } from "vitest"
import {
  BRAIN_URL,
  PRESENCE_BY_KIND,
  PRESENCE_KINDS,
  TINY_MARKET_LABELS,
  TINY_MINT,
  WALLET,
  getPresenceEntry,
  getTinyMarketLink,
  isVerifiedTeenyDestination,
  normalizePresenceKind,
} from "./presence-registry"

describe("Presence null-prototype registry and destination verifier", () => {
  it("resolves all 7 presence entries and 3 $TINY market links with frozen records", () => {
    expect(Object.isFrozen(PRESENCE_KINDS)).toBe(true)
    expect(Object.isFrozen(PRESENCE_BY_KIND)).toBe(true)
    expect(Object.getPrototypeOf(PRESENCE_BY_KIND)).toBeNull()
    expect(TINY_MARKET_LABELS).toEqual(["pump.fun", "dexscreener", "solscan"])

    const solana = getPresenceEntry("  SOLANA ")
    expect(solana?.href).toContain(WALLET)
    expect(Object.isFrozen(solana)).toBe(true)

    const dex = getTinyMarketLink("  DexScreener ")
    expect(dex?.href).toBe(`https://dexscreener.com/solana/${TINY_MINT}`)
    expect(isVerifiedTeenyDestination(BRAIN_URL)).toBe(true)
    expect(isVerifiedTeenyDestination(`https://pump.fun/coin/${TINY_MINT}`)).toBe(true)
  })

  it("rejects prototype keys, controls, bidi/zero-width chars, and unverified URLs", () => {
    for (const bad of [
      "__proto__",
      "constructor",
      "toString",
      "valueOf",
      "github\u200b",
      "x\u202e",
      "solana\u0000",
      "pump.fun\ud800",
      "",
      "   ",
      null,
      undefined,
      42,
    ]) {
      expect(normalizePresenceKind(bad)).toBeNull()
      expect(getPresenceEntry(bad)).toBeNull()
      expect(getTinyMarketLink(bad)).toBeNull()
    }

    expect(isVerifiedTeenyDestination("https://pump.fun/coin/FakeMint1111111111111111111111111111")).toBe(false)
    expect(isVerifiedTeenyDestination(`${BRAIN_URL}\u200b`)).toBe(false)
  })
})

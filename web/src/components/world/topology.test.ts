import { describe, expect, it } from "vitest"
import {
  PLATFORM_IDS,
  PLATFORM_NEIGHBORS,
  PLATFORM_REGISTRY,
  areTerracesConnected,
  findShortestTerraceRoute,
  getTerraceTopics,
  normalizePlatformId,
} from "./topology"

describe("World terrace topology graph and shortest-hop navigator", () => {
  it("connects all 21 terraces and finds shortest bridge routes deterministically", () => {
    expect(PLATFORM_IDS).toHaveLength(21)
    expect(Object.getPrototypeOf(PLATFORM_REGISTRY)).toBeNull()
    expect(Object.getPrototypeOf(PLATFORM_NEIGHBORS)).toBeNull()

    for (const id of PLATFORM_IDS) {
      const route = findShortestTerraceRoute("core", id)
      expect(route).not.toBeNull()
      expect(route![0]).toBe("core")
      expect(route![route!.length - 1]).toBe(id)
      for (let i = 1; i < route!.length; i += 1) {
        expect(areTerracesConnected(route![i - 1], route![i])).toBe(true)
      }
    }

    expect(findShortestTerraceRoute("  CORE ", " gate ")).toEqual(["core", "plan", "gate"])
    expect(findShortestTerraceRoute("ship", "ship")).toEqual(["ship"])
    expect(getTerraceTopics("  SHIP ").map((t) => t.id)).toEqual(["receipts"])
  })

  it("rejects prototype keys, controls, invisible format chars, and unknown terraces", () => {
    for (const bad of [
      "__proto__",
      "constructor",
      "toString",
      "core\u200b",
      "ship\u202e",
      "gate\u0000",
      "omen\ud800",
      "atlantis",
      "",
      null,
      undefined,
    ]) {
      expect(normalizePlatformId(bad)).toBeNull()
      expect(findShortestTerraceRoute("core", bad)).toBeNull()
      expect(areTerracesConnected("core", bad)).toBe(false)
      expect(getTerraceTopics(bad)).toEqual([])
    }
  })
})

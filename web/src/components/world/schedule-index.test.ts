import { describe, expect, it } from "vitest"
import {
  DUTIES_BY_HAND,
  DUTIES_BY_PLATFORM,
  DUTY_IDS,
  DUTY_REGISTRY,
  findNextBookedSlot,
  normalizeDutyId,
  normalizeHandId,
  selectDutiesForHand,
  selectDutiesOnPlatform,
} from "./schedule-index"

describe("World schedule index, hand-to-duty lookup, and next-slot finder", () => {
  it("indexes duties into frozen null-prototype registries by id, platform, and hand", () => {
    expect(Object.isFrozen(DUTY_IDS)).toBe(true)
    expect(Object.getPrototypeOf(DUTY_REGISTRY)).toBeNull()
    expect(Object.getPrototypeOf(DUTIES_BY_HAND)).toBeNull()
    expect(Object.getPrototypeOf(DUTIES_BY_PLATFORM)).toBeNull()

    expect(selectDutiesForHand(" DRIPSPLAN ")).toEqual(["wallet"])
    expect(selectDutiesForHand("guard")).toEqual(["guard"])
    expect(selectDutiesOnPlatform(" SHOUT ")).toContain("x")
    expect(selectDutiesOnPlatform("home")).toEqual(expect.arrayContaining(["dream", "mind", "patch"]))
  })

  it("computes the upcoming booked slot in UTC minutes and rejects invalid inputs or prototype keys", () => {
    // 03:00 UTC -> next `mind` slot is 03:30 UTC (30 minutes away)
    const atThreeUtc = Date.parse("2026-12-27T03:00:00Z")
    const nextMind = findNextBookedSlot(atThreeUtc, " MIND ")
    expect(nextMind).not.toBeNull()
    expect(Object.getPrototypeOf(nextMind)).toBeNull()
    expect(nextMind?.slot.job).toBe("mind")
    expect(nextMind?.startUtcMinutes).toBe(210)
    expect(nextMind?.startsInMinutes).toBe(30)

    // Wrap-around past 15:30 UTC -> next `mind` slot is 03:30 UTC tomorrow (12h = 720 min)
    const atFifteenThirtyRest = Date.parse("2026-12-27T16:00:00Z")
    const wrappedMind = findNextBookedSlot(atFifteenThirtyRest, "mind")
    expect(wrappedMind?.slot.at).toBe("03:30")
    expect(wrappedMind?.startsInMinutes).toBe(690)

    expect(findNextBookedSlot(Number.NaN)).toBeNull()
    for (const bad of ["__proto__", "constructor", "wallet\u200b", "unknown", "", null]) {
      expect(normalizeDutyId(bad)).toBeNull()
      expect(normalizeHandId(bad)).toBeNull()
      expect(selectDutiesForHand(bad)).toEqual([])
      expect(selectDutiesOnPlatform(bad)).toEqual([])
      expect(findNextBookedSlot(atThreeUtc, bad)).toBeNull()
    }
  })
})

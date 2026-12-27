import { describe, expect, it } from "vitest"
import {
  HAT_IDS,
  HAT_REGISTRY,
  TODO_IDS,
  TODO_REGISTRY,
  TOTAL_WARDROBE_COST,
  normalizeHatId,
  normalizeTodoId,
  summarizeHatWardrobe,
  summarizeTodoProgress,
} from "./activities-catalog"

describe("World activities null-prototype todo and hat wardrobe catalog", () => {
  it("deduplicates todo progress in canonical order and computes spark wardrobe affordability", () => {
    expect(Object.isFrozen(TODO_IDS)).toBe(true)
    expect(Object.isFrozen(HAT_IDS)).toBe(true)
    expect(Object.getPrototypeOf(TODO_REGISTRY)).toBeNull()
    expect(Object.getPrototypeOf(HAT_REGISTRY)).toBeNull()
    expect(TOTAL_WARDROBE_COST).toBe(148)

    const progress = summarizeTodoProgress([" DOOR ", "meet", "door", "__proto__", "unknown"])
    expect(Object.getPrototypeOf(progress)).toBeNull()
    expect(Object.isFrozen(progress)).toBe(true)
    expect(progress.completed).toEqual(["meet", "door"])
    expect(progress.doneCount).toBe(2)
    expect(progress.totalCount).toBe(15)
    expect(progress.allDone).toBe(false)

    const wardrobe = summarizeHatWardrobe({
      sparks: 20.9,
      owned: ["hard"],
      wearing: "hard",
    })
    expect(Object.getPrototypeOf(wardrobe)).toBeNull()
    expect(wardrobe.sparks).toBe(20)
    expect(wardrobe.owned).toEqual(["hard"])
    expect(wardrobe.wearing).toBe("hard")
    expect(wardrobe.affordableUnowned).toEqual(["party", "phones"])
    expect(wardrobe.spentSparks).toBe(12)
    expect(wardrobe.sparksNeededForAll).toBe(148 - 12 - 20)
  })

  it("rejects unowned wearing hats, negative/NaN sparks, prototype keys, and control characters", () => {
    const empty = summarizeTodoProgress(null)
    expect(Object.is(empty.ratio, 0)).toBe(true)

    const forged = summarizeHatWardrobe({
      sparks: -0,
      owned: ["party"],
      wearing: "crown",
    })
    expect(Object.is(forged.sparks, 0)).toBe(true)
    expect(forged.wearing).toBeNull()
    expect(forged.affordableUnowned).toEqual([])

    for (const bad of ["__proto__", "constructor", "party\u200b", "meet\u0000", "", null]) {
      expect(normalizeTodoId(bad)).toBeNull()
      expect(normalizeHatId(bad)).toBeNull()
    }
  })
})

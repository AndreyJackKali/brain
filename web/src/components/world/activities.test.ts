import { describe, expect, it } from "vitest"
import { BALL_RADIUS, kick, newJam, nextDrop, PADS, readPurse, roll } from "./activities"

describe("world activities edge cases", () => {
  it("displaces and propels the ball even when kicked from its exact centre", () => {
    const ball = { x: 10, z: 20, vx: 0, vz: 0 }
    expect(kick(ball, 10, 20, 0.5, 6)).toBe(true)
    expect(Math.hypot(ball.x - 10, ball.z - 20)).toBeCloseTo(0.5 + BALL_RADIUS, 6)
    expect(Math.hypot(ball.vx, ball.vz)).toBeCloseTo(6, 6)
  })

  it("ignores non-positive or non-finite dt in roll without mutating the ball", () => {
    for (const dt of [0, -1, Number.NaN, Number.POSITIVE_INFINITY]) {
      const ball = { x: 10, z: 20, vx: 3, vz: -2 }
      expect(roll(ball, dt)).toBe(false)
      expect(ball).toEqual({ x: 10, z: 20, vx: 3, vz: -2 })
    }
  })

  it("terminates newJam with valid non-repeating pad indices even for a constant or out-of-range RNG", () => {
    for (const rng of [() => 0, () => 1, () => -0.5, () => Number.NaN]) {
      const jam = newJam(rng)
      expect(jam.tune).toHaveLength(5)
      for (let i = 0; i < jam.tune.length; i++) {
        expect(jam.tune[i]).toBeGreaterThanOrEqual(0)
        expect(jam.tune[i]).toBeLessThan(PADS.length)
        if (i > 0) expect(jam.tune[i]).not.toBe(jam.tune[i - 1])
      }
      expect(nextDrop("plan", rng)).toBeDefined()
    }
  })

  it("strips UTF-8 BOM and clamps unsafe sparks in readPurse", () => {
    const bom = readPurse('\uFEFF{"sparks":12,"owned":["party"],"wearing":"party"}')
    expect(bom).toEqual({ sparks: 12, owned: ["party"], wearing: "party" })
    const huge = readPurse('{"sparks":1e30,"owned":[],"wearing":null}')
    expect(huge.sparks).toBe(Number.MAX_SAFE_INTEGER)
  })
})

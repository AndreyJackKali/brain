import { describe, expect, it } from "vitest"
import {
  ELECTION_URL,
  GLASGOW_MILESTONES,
  GLASGOW_PHASES,
  RULES_2024_URL,
  X_JOIN_URL,
  isTrustedGlasgowCampaignHref,
  nextGlasgowMilestone,
  resolveGlasgowPhase,
} from "./schedule"

describe("Glasgow campaign schedule phases and trusted link guards", () => {
  it("freezes milestones in chronological order and resolves every election phase", () => {
    expect(Object.isFrozen(GLASGOW_PHASES)).toBe(true)
    expect(Object.isFrozen(GLASGOW_MILESTONES)).toBe(true)
    expect(GLASGOW_MILESTONES).toHaveLength(4)
    for (let i = 1; i < GLASGOW_MILESTONES.length; i += 1) {
      expect(GLASGOW_MILESTONES[i].epochMs).toBeGreaterThan(GLASGOW_MILESTONES[i - 1].epochMs)
    }

    expect(resolveGlasgowPhase("2026-12-27T20:00Z")).toBe("pre-nominations")
    expect(resolveGlasgowPhase("2027-01-13T10:00Z")).toBe("nominations-open")
    expect(resolveGlasgowPhase("2027-02-03T12:00Z")).toBe("nominations-closed")
    expect(resolveGlasgowPhase("2027-03-18T09:00Z")).toBe("voting-open")
    expect(resolveGlasgowPhase("2027-03-19T16:00Z")).toBe("election-closed")

    expect(nextGlasgowMilestone("2026-12-27T20:00Z")?.at).toBe("2027-01-13T10:00Z")
    expect(nextGlasgowMilestone("2027-03-18T12:00Z")?.at).toBe("2027-03-19T16:00Z")
    expect(nextGlasgowMilestone("2027-03-19T16:00Z")).toBeNull()
  })

  it("rejects impossible calendar dates, non-finite numbers, and unsafe URLs", () => {
    for (const bad of [
      "2027-02-29T10:00Z",
      "2027-01-13T10:00Z\u200b",
      "2027-01-13T25:00Z",
      Number.NaN,
      Number.POSITIVE_INFINITY,
      -1,
      null,
      undefined,
      "__proto__",
    ]) {
      expect(resolveGlasgowPhase(bad)).toBeNull()
      expect(nextGlasgowMilestone(bad)).toBeNull()
    }

    expect(isTrustedGlasgowCampaignHref(ELECTION_URL)).toBe(true)
    expect(isTrustedGlasgowCampaignHref(RULES_2024_URL)).toBe(true)
    expect(isTrustedGlasgowCampaignHref(X_JOIN_URL)).toBe(true)
    expect(isTrustedGlasgowCampaignHref("http://www.gla.ac.uk/myglasgow/students/uofgrector")).toBe(false)
    expect(isTrustedGlasgowCampaignHref("https://user:pass@www.gla.ac.uk/myglasgow/students")).toBe(false)
    expect(isTrustedGlasgowCampaignHref("https://www.gla.ac.uk:8443/myglasgow/students")).toBe(false)
    expect(isTrustedGlasgowCampaignHref("https://evil.example/myglasgow/students")).toBe(false)
    expect(isTrustedGlasgowCampaignHref(`${ELECTION_URL}\u202e`)).toBe(false)
  })
})

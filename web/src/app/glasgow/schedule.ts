import {
  DATES,
  ELECTION_URL,
  NEEDS,
  PROMISES,
  RULES_2024_URL,
  STATUS,
  X_JOIN_URL,
  type ElectionDate,
} from "./campaign"

const GLASGOW_PHASES = Object.freeze([
  "pre-nominations",
  "nominations-open",
  "nominations-closed",
  "voting-open",
  "election-closed",
] as const)

type GlasgowPhase = (typeof GLASGOW_PHASES)[number]

interface GlasgowMilestone extends Readonly<ElectionDate> {
  readonly epochMs: number
}

const STRICT_ISO_UTC = /^(\d{4})-(\d{2})-(\d{2})T([01]\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?Z$/

function hasUnsafeControlOrFormatChar(value: string): boolean {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i)
    if (
      code <= 0x1f ||
      (code >= 0x7f && code <= 0x9f) ||
      (code >= 0x200b && code <= 0x200f) ||
      (code >= 0x202a && code <= 0x202e) ||
      (code >= 0x2060 && code <= 0x2069) ||
      code === 0xfeff ||
      (code >= 0xd800 && code <= 0xdfff)
    ) {
      return true
    }
  }
  return false
}

function parseStrictInstantMs(at: unknown): number | null {
  if (typeof at === "number") {
    if (!Number.isFinite(at) || at < 0) return null
    return at === 0 ? 0 : at
  }
  if (typeof at !== "string" || hasUnsafeControlOrFormatChar(at)) return null
  const trimmed = at.trim()
  const match = STRICT_ISO_UTC.exec(trimmed)
  if (!match) return null
  const isoDay = `${match[1]}-${match[2]}-${match[3]}`
  const checkDay = new Date(`${isoDay}T00:00:00Z`)
  if (Number.isNaN(checkDay.getTime()) || checkDay.toISOString().slice(0, 10) !== isoDay) {
    return null
  }
  const sec = match[6] ?? "00"
  const ms = Date.parse(`${isoDay}T${match[4]}:${match[5]}:${sec}Z`)
  return Number.isFinite(ms) ? ms : null
}

const GLASGOW_MILESTONES: readonly GlasgowMilestone[] = Object.freeze(
  DATES.map((entry) => {
    const epochMs = parseStrictInstantMs(entry.at)
    if (epochMs === null) {
      throw new Error(`Invalid Glasgow campaign date: ${entry.at}`)
    }
    return Object.freeze({ ...entry, epochMs })
  })
)

function resolveGlasgowPhase(at: unknown): GlasgowPhase | null {
  const ms = parseStrictInstantMs(at)
  if (ms === null) return null
  if (ms < GLASGOW_MILESTONES[0].epochMs) return "pre-nominations"
  if (ms < GLASGOW_MILESTONES[1].epochMs) return "nominations-open"
  if (ms < GLASGOW_MILESTONES[2].epochMs) return "nominations-closed"
  if (ms < GLASGOW_MILESTONES[3].epochMs) return "voting-open"
  return "election-closed"
}

function nextGlasgowMilestone(at: unknown): GlasgowMilestone | null {
  const ms = parseStrictInstantMs(at)
  if (ms === null) return null
  for (const milestone of GLASGOW_MILESTONES) {
    if (ms < milestone.epochMs) return milestone
  }
  return null
}

function isTrustedGlasgowCampaignHref(raw: unknown): boolean {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return false
  const trimmed = raw.trim()
  if (!trimmed) return false
  let parsed: URL
  try {
    parsed = new URL(trimmed)
  } catch {
    return false
  }
  if (parsed.protocol !== "https:" || parsed.username || parsed.password || parsed.port) {
    return false
  }
  const host = parsed.hostname.toLowerCase()
  if (host === "www.gla.ac.uk") {
    return parsed.pathname.startsWith("/myglasgow/") || parsed.pathname.startsWith("/media/")
  }
  if (host === "x.com") {
    return parsed.pathname === "/intent/post"
  }
  return false
}

export {
  DATES,
  ELECTION_URL,
  GLASGOW_MILESTONES,
  GLASGOW_PHASES,
  NEEDS,
  PROMISES,
  RULES_2024_URL,
  STATUS,
  X_JOIN_URL,
  isTrustedGlasgowCampaignHref,
  nextGlasgowMilestone,
  parseStrictInstantMs,
  resolveGlasgowPhase,
}
export type { ElectionDate, GlasgowMilestone, GlasgowPhase }

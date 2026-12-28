import { checkSnapshot, type HomeSnapshot } from "./snapshot"

const DEFAULT_MAX_SNAPSHOT_AGE_MS = 3_600_000

const SNAPSHOT_SURFACES = Object.freeze(["receipts", "stats"] as const)
type SnapshotSurface = (typeof SNAPSHOT_SURFACES)[number]
type SurfaceStatus = "live" | "missing" | "unavailable"

const SURFACE_LOOKUP: Record<string, SnapshotSurface> = Object.assign(
  Object.create(null) as Record<string, SnapshotSurface>,
  Object.fromEntries(SNAPSHOT_SURFACES.map((surface) => [surface, surface]))
)

export interface SnapshotHealthSummary {
  readonly valid: boolean
  readonly receiptsStatus: "live" | "unavailable"
  readonly statsStatus: SurfaceStatus
  readonly fullyLive: boolean
  readonly headSeq?: number
  readonly statsDate?: string
  readonly ageMs?: number
  readonly isStale?: boolean
}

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

function normalizeSnapshotSurface(raw: unknown): SnapshotSurface | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  return key && Object.hasOwn(SURFACE_LOOKUP, key) ? SURFACE_LOOKUP[key] : null
}

function snapshotAgeMs(rawSnapshot: unknown, nowMs: number): number | undefined {
  if (typeof nowMs !== "number" || !Number.isFinite(nowMs)) return undefined
  const checked = checkSnapshot(rawSnapshot)
  if (!checked) return undefined
  const generatedMs = Date.parse(checked.generatedAt)
  if (!Number.isFinite(generatedMs) || nowMs < generatedMs) return undefined
  const diff = Math.floor(nowMs - generatedMs)
  return diff === 0 ? 0 : diff
}

function selectSnapshotSurfaceStatus(
  rawSnapshot: unknown,
  rawSurface: unknown
): SurfaceStatus | undefined {
  const surface = normalizeSnapshotSurface(rawSurface)
  if (!surface) return undefined
  const checked = checkSnapshot(rawSnapshot)
  if (!checked) return "unavailable"
  return surface === "receipts" ? checked.receipts.source : checked.stats.source
}

function summarizeSnapshotHealth(
  rawSnapshot: unknown,
  options: { nowMs?: number; maxAgeMs?: number } = {}
): SnapshotHealthSummary {
  const summary = Object.create(null) as Record<string, unknown>
  const checked: HomeSnapshot | undefined = checkSnapshot(rawSnapshot)
  if (!checked) {
    summary.valid = false
    summary.receiptsStatus = "unavailable"
    summary.statsStatus = "unavailable"
    summary.fullyLive = false
    return Object.freeze(summary) as unknown as SnapshotHealthSummary
  }

  const receiptsLive = checked.receipts.source === "live"
  const statsLive = checked.stats.source === "live"
  summary.valid = true
  summary.receiptsStatus = checked.receipts.source
  summary.statsStatus = checked.stats.source
  summary.fullyLive = receiptsLive && statsLive

  if (checked.receipts.source === "live") {
    summary.headSeq = checked.receipts.head === 0 ? 0 : checked.receipts.head
  }
  if (checked.stats.source === "live") {
    summary.statsDate = checked.stats.date
  }

  if (options.nowMs !== undefined) {
    const age = snapshotAgeMs(checked, options.nowMs)
    if (age !== undefined) {
      const maxAge =
        options.maxAgeMs === undefined
          ? DEFAULT_MAX_SNAPSHOT_AGE_MS
          : typeof options.maxAgeMs === "number" && Number.isFinite(options.maxAgeMs) && options.maxAgeMs >= 0
            ? options.maxAgeMs
            : undefined
      summary.ageMs = age
      if (maxAge !== undefined) {
        summary.isStale = age > maxAge
      }
    }
  }

  return Object.freeze(summary) as unknown as SnapshotHealthSummary
}

export {
  DEFAULT_MAX_SNAPSHOT_AGE_MS,
  SNAPSHOT_SURFACES,
  normalizeSnapshotSurface,
  selectSnapshotSurfaceStatus,
  snapshotAgeMs,
  summarizeSnapshotHealth,
  type SnapshotSurface,
  type SurfaceStatus,
}

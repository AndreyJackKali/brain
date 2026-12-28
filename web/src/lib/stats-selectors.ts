import { STAT_METRICS, parseStats, statLabel, type Snapshot, type Stat, type StatSource } from "./stats"

const STAT_SOURCES = Object.freeze(["x", "moltbook", "github"] as const satisfies readonly StatSource[])

const SOURCE_LOOKUP: Record<string, StatSource> = Object.assign(
  Object.create(null) as Record<string, StatSource>,
  Object.fromEntries(STAT_SOURCES.map((source) => [source, source]))
)

const METRICS_BY_SOURCE: Readonly<Record<StatSource, ReadonlySet<string>>> = Object.freeze(
  Object.assign(
    Object.create(null) as Record<StatSource, ReadonlySet<string>>,
    {
      x: new Set<string>(STAT_METRICS.x),
      moltbook: new Set<string>(STAT_METRICS.moltbook),
      github: new Set<string>(STAT_METRICS.github),
    }
  )
)

type IndexedSnapshot = Readonly<Record<StatSource, Readonly<Record<string, number>>>>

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

function normalizeStatSource(raw: unknown): StatSource | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  if (!key || !Object.hasOwn(SOURCE_LOOKUP, key)) return null
  return SOURCE_LOOKUP[key]
}

function normalizeStatMetric(rawSource: unknown, rawMetric: unknown): string | null {
  const source = normalizeStatSource(rawSource)
  if (!source || typeof rawMetric !== "string" || hasUnsafeControlOrFormatChar(rawMetric)) {
    return null
  }
  const metric = rawMetric.trim().toLowerCase()
  return METRICS_BY_SOURCE[source].has(metric) ? metric : null
}

function isValidNonNegativeCount(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0
}

function indexSnapshotStats(snapshot: Snapshot | null | undefined): IndexedSnapshot {
  const buckets: Record<StatSource, Record<string, number>> = Object.assign(
    Object.create(null) as Record<StatSource, Record<string, number>>,
    {
      x: Object.create(null) as Record<string, number>,
      moltbook: Object.create(null) as Record<string, number>,
      github: Object.create(null) as Record<string, number>,
    }
  )

  if (snapshot && typeof snapshot === "object" && Array.isArray(snapshot.stats)) {
    for (const item of snapshot.stats) {
      if (!item || typeof item !== "object") continue
      const source = normalizeStatSource(item.source)
      const metric = normalizeStatMetric(source, item.metric)
      if (!source || !metric || !isValidNonNegativeCount(item.value)) continue
      buckets[source][metric] = item.value === 0 ? 0 : item.value
    }
  }

  return Object.freeze(
    Object.assign(
      Object.create(null) as Record<StatSource, Readonly<Record<string, number>>>,
      {
        x: Object.freeze(buckets.x),
        moltbook: Object.freeze(buckets.moltbook),
        github: Object.freeze(buckets.github),
      }
    )
  )
}

function selectStatMetric(
  snapshot: Snapshot | null | undefined,
  rawSource: unknown,
  rawMetric: unknown
): number | undefined {
  const source = normalizeStatSource(rawSource)
  const metric = normalizeStatMetric(source, rawMetric)
  if (!source || !metric) return undefined
  const indexed = indexSnapshotStats(snapshot)
  return Object.hasOwn(indexed[source], metric) ? indexed[source][metric] : undefined
}

export {
  METRICS_BY_SOURCE,
  STAT_METRICS,
  STAT_SOURCES,
  indexSnapshotStats,
  normalizeStatMetric,
  normalizeStatSource,
  parseStats,
  selectStatMetric,
  statLabel,
}
export type { IndexedSnapshot, Snapshot, Stat, StatSource }

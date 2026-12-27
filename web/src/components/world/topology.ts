import { TOPICS, type Topic } from "./about"
import { LINKS, PLATFORMS, type Platform, type PlatformId } from "./layout"

const PLATFORM_IDS = Object.freeze(
  PLATFORMS.map((platform) => platform.id) as readonly PlatformId[]
)

const PLATFORM_ID_LOOKUP: Record<string, PlatformId> = Object.assign(
  Object.create(null) as Record<string, PlatformId>,
  Object.fromEntries(PLATFORM_IDS.map((id) => [id, id]))
)

const PLATFORM_REGISTRY: Readonly<Record<PlatformId, Readonly<Platform>>> = Object.freeze(
  Object.assign(
    Object.create(null) as Record<PlatformId, Readonly<Platform>>,
    Object.fromEntries(PLATFORMS.map((platform) => [platform.id, Object.freeze({ ...platform })]))
  )
)

function buildAdjacency(): Readonly<Record<PlatformId, readonly PlatformId[]>> {
  const buckets = Object.create(null) as Record<PlatformId, Set<PlatformId>>
  for (const id of PLATFORM_IDS) {
    buckets[id] = new Set<PlatformId>()
  }
  for (const [a, b] of LINKS) {
    buckets[a].add(b)
    buckets[b].add(a)
  }
  const out = Object.create(null) as Record<PlatformId, readonly PlatformId[]>
  for (const id of PLATFORM_IDS) {
    out[id] = Object.freeze(Array.from(buckets[id]))
  }
  return Object.freeze(out)
}

function buildTopicsByPlatform(): Readonly<Record<PlatformId, readonly Readonly<Topic>[]>> {
  const buckets = Object.create(null) as Record<PlatformId, Readonly<Topic>[]>
  for (const id of PLATFORM_IDS) {
    buckets[id] = []
  }
  for (const topic of TOPICS) {
    buckets[topic.on].push(
      Object.freeze({
        ...topic,
        text: Object.freeze([...topic.text]),
        links: Object.freeze(topic.links.map((l) => Object.freeze({ ...l }))),
      }) as Readonly<Topic>
    )
  }
  const out = Object.create(null) as Record<PlatformId, readonly Readonly<Topic>[]>
  for (const id of PLATFORM_IDS) {
    out[id] = Object.freeze(buckets[id])
  }
  return Object.freeze(out)
}

const PLATFORM_NEIGHBORS = buildAdjacency()
const TOPICS_ON_PLATFORM = buildTopicsByPlatform()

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

function normalizePlatformId(raw: unknown): PlatformId | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  if (!key || !Object.hasOwn(PLATFORM_ID_LOOKUP, key)) return null
  return PLATFORM_ID_LOOKUP[key]
}

function areTerracesConnected(rawA: unknown, rawB: unknown): boolean {
  const a = normalizePlatformId(rawA)
  const b = normalizePlatformId(rawB)
  if (!a || !b) return false
  return PLATFORM_NEIGHBORS[a].includes(b)
}

function findShortestTerraceRoute(rawFrom: unknown, rawTo: unknown): readonly PlatformId[] | null {
  const start = normalizePlatformId(rawFrom)
  const goal = normalizePlatformId(rawTo)
  if (!start || !goal) return null
  if (start === goal) return Object.freeze([start])

  const visited = new Set<PlatformId>([start])
  const parent = new Map<PlatformId, PlatformId>()
  const queue: PlatformId[] = [start]

  while (queue.length > 0) {
    const current = queue.shift()!
    for (const neighbor of PLATFORM_NEIGHBORS[current]) {
      if (visited.has(neighbor)) continue
      visited.add(neighbor)
      parent.set(neighbor, current)
      if (neighbor === goal) {
        const path: PlatformId[] = [goal]
        let step: PlatformId | undefined = current
        while (step !== undefined) {
          path.push(step)
          step = parent.get(step)
        }
        path.reverse()
        return Object.freeze(path)
      }
      queue.push(neighbor)
    }
  }
  return null
}

function getTerraceTopics(rawPlatform: unknown): readonly Readonly<Topic>[] {
  const id = normalizePlatformId(rawPlatform)
  return id ? TOPICS_ON_PLATFORM[id] : Object.freeze([])
}

export {
  PLATFORM_IDS,
  PLATFORM_NEIGHBORS,
  PLATFORM_REGISTRY,
  TOPICS_ON_PLATFORM,
  areTerracesConnected,
  findShortestTerraceRoute,
  getTerraceTopics,
  normalizePlatformId,
}

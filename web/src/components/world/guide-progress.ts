import { TOPICS, type TopicId } from './about'
import { byId, type PlatformId } from './layout'

export const GUIDE_HEIGHT_OFFSET = 1.95
export const GUIDE_SPOT_REACH = 1.9
export const GUIDE_SEEN_SCALAR = 0.4
export const GUIDE_UNSEEN_SCALAR = 1.9

export interface GuideStandCoord {
  id: TopicId
  name: string
  on: PlatformId
  x: number
  y: number
  z: number
  reach: number
  prompt: string
}

export interface GuideCompletionSummary {
  seen: TopicId[]
  unseen: TopicId[]
  seenCount: number
  totalCount: number
  fraction: number
  allRead: boolean
}

const normZero = (n: number): number => (n === 0 ? 0 : n)

export const GUIDE_STAND_BY_TOPIC: Readonly<Record<TopicId, GuideStandCoord>> = (() => {
  const map = Object.create(null) as Record<TopicId, GuideStandCoord>
  for (const t of TOPICS) {
    const p = byId[t.on]
    map[t.id] = Object.freeze({
      id: t.id,
      name: t.name,
      on: t.on,
      x: normZero(p.x + t.x),
      y: normZero(p.y + GUIDE_HEIGHT_OFFSET),
      z: normZero(p.z + t.z),
      reach: GUIDE_SPOT_REACH,
      prompt: `read about ${t.name}`,
    })
  }
  return Object.freeze(map)
})()

export function normalizeSeenTopics(ids: readonly unknown[] | null | undefined): TopicId[] {
  if (!Array.isArray(ids)) return []
  const seen = new Set<TopicId>()
  const ordered: TopicId[] = []
  for (const raw of ids) {
    if (typeof raw === 'string' && Object.hasOwn(GUIDE_STAND_BY_TOPIC, raw)) {
      const id = raw as TopicId
      if (!seen.has(id)) {
        seen.add(id)
        ordered.push(id)
      }
    }
  }
  return ordered
}

export function guideColorMultiplier(id: string, seenIds: readonly unknown[] | null | undefined): number | null {
  if (typeof id !== 'string' || !Object.hasOwn(GUIDE_STAND_BY_TOPIC, id)) return null
  const seen = normalizeSeenTopics(seenIds)
  return seen.includes(id as TopicId) ? GUIDE_SEEN_SCALAR : GUIDE_UNSEEN_SCALAR
}

export function summarizeGuideCompletion(seenIds: readonly unknown[] | null | undefined): GuideCompletionSummary {
  const seen = normalizeSeenTopics(seenIds)
  const seenSet = new Set<TopicId>(seen)
  const unseen = TOPICS.map((t) => t.id).filter((id) => !seenSet.has(id))
  const totalCount = TOPICS.length
  return {
    seen,
    unseen,
    seenCount: seen.length,
    totalCount,
    fraction: totalCount > 0 ? seen.length / totalCount : 1,
    allRead: unseen.length === 0,
  }
}

export function nearestUnreadGuideStand(
  px: number,
  pz: number,
  seenIds: readonly unknown[] | null | undefined = [],
): (GuideStandCoord & { distance: number }) | null {
  if (!Number.isFinite(px) || !Number.isFinite(pz)) return null
  const seenSet = new Set<TopicId>(normalizeSeenTopics(seenIds))
  let best: (GuideStandCoord & { distance: number }) | null = null
  for (const t of TOPICS) {
    if (seenSet.has(t.id)) continue
    const stand = GUIDE_STAND_BY_TOPIC[t.id]
    const distance = Math.hypot(stand.x - px, stand.z - pz)
    if (!best || distance < best.distance) {
      best = { ...stand, distance }
    }
  }
  return best
}

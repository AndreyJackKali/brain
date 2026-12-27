import { TOPICS, type Topic, type TopicId } from './about'
import { byId, type PlatformId } from './layout'

export interface TopicStandSummary {
  readonly id: TopicId
  readonly platform: PlatformId
  readonly worldX: number
  readonly worldZ: number
  readonly linkCount: number
  readonly paragraphCount: number
}

const FORBIDDEN_KEYS = new Set(['__proto__', 'constructor', 'prototype', 'toString', 'valueOf'])

function hasUnsafeChar(value: string): boolean {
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

const TOPIC_INDEX: Readonly<Record<string, Readonly<Topic>>> = (() => {
  const table = Object.create(null) as Record<string, Readonly<Topic>>
  for (const topic of TOPICS) {
    table[topic.id] = Object.freeze({
      ...topic,
      text: Object.freeze([...topic.text]) as unknown as string[],
      links: Object.freeze(topic.links.map((l) => Object.freeze({ ...l }))) as unknown as { label: string; href: string }[],
    })
  }
  return Object.freeze(table)
})()

const PLATFORM_TOPIC_INDEX: Readonly<Record<string, readonly TopicId[]>> = (() => {
  const grouped = Object.create(null) as Record<string, TopicId[]>
  for (const topic of TOPICS) {
    if (!Object.hasOwn(grouped, topic.on)) {
      grouped[topic.on] = []
    }
    grouped[topic.on].push(topic.id)
  }
  const frozen = Object.create(null) as Record<string, readonly TopicId[]>
  for (const key of Object.keys(grouped)) {
    frozen[key] = Object.freeze(grouped[key])
  }
  return Object.freeze(frozen)
})()

export function normalizeTopicId(raw: unknown): TopicId | null {
  if (typeof raw !== 'string' || hasUnsafeChar(raw)) return null
  const key = raw.trim().replace(/^#+/, '').trim().toLowerCase()
  if (!key || FORBIDDEN_KEYS.has(key)) return null
  if (key === 'find') return 'x'
  return Object.hasOwn(TOPIC_INDEX, key) ? (key as TopicId) : null
}

export function lookupTopic(rawId: unknown): Readonly<Topic> | undefined {
  const id = normalizeTopicId(rawId)
  return id ? TOPIC_INDEX[id] : undefined
}

export function topicsOnPlatform(rawPlatform: unknown): readonly TopicId[] {
  if (typeof rawPlatform !== 'string' || hasUnsafeChar(rawPlatform)) return Object.freeze([])
  const key = rawPlatform.trim().toLowerCase()
  if (!key || FORBIDDEN_KEYS.has(key) || !Object.hasOwn(PLATFORM_TOPIC_INDEX, key)) {
    return Object.freeze([])
  }
  return PLATFORM_TOPIC_INDEX[key]
}

export function summarizeTopicStand(rawId: unknown): TopicStandSummary | undefined {
  const topic = lookupTopic(rawId)
  if (!topic || !Object.hasOwn(byId, topic.on)) return undefined
  const platform = byId[topic.on]
  return Object.freeze({
    id: topic.id,
    platform: topic.on,
    worldX: platform.x + topic.x,
    worldZ: platform.z + topic.z,
    linkCount: topic.links.length,
    paragraphCount: topic.text.length,
  })
}

export function countUnreadTopics(seenIds: unknown): number {
  const seen = new Set<TopicId>()
  if (Array.isArray(seenIds)) {
    for (const item of seenIds) {
      const norm = normalizeTopicId(item)
      if (norm) seen.add(norm)
    }
  }
  return TOPICS.length - seen.size
}

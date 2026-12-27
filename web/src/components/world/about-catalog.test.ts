import { describe, expect, it } from 'vitest'
import { TOPICS } from './about'
import {
  countUnreadTopics,
  lookupTopic,
  normalizeTopicId,
  summarizeTopicStand,
  topicsOnPlatform,
} from './about-catalog'

describe('world about-catalog selectors', () => {
  it('normalizes topic ids, legacy #find alias, and rejects prototype keys or bidi controls', () => {
    expect(normalizeTopicId('  #Evolve ')).toBe('evolve')
    expect(normalizeTopicId('#find')).toBe('x')
    expect(normalizeTopicId('__proto__')).toBeNull()
    expect(normalizeTopicId('constructor')).toBeNull()
    expect(normalizeTopicId('me\u200b')).toBeNull()
  })

  it('returns frozen topic entries, platform topic indexes, and world stand coordinates', () => {
    const topic = lookupTopic('me')
    expect(topic?.on).toBe('core')
    expect(Object.isFrozen(topic)).toBe(true)

    expect(topicsOnPlatform('ship')).toEqual(['receipts'])
    expect(topicsOnPlatform('__proto__')).toEqual([])

    const stand = summarizeTopicStand('receipts')
    expect(stand).toEqual({
      id: 'receipts',
      platform: 'ship',
      worldX: 26 - 3.4,
      worldZ: 52 - 3.4,
      linkCount: 1,
      paragraphCount: 1,
    })
  })

  it('counts unread topics with deduplication and legacy alias folding', () => {
    expect(countUnreadTopics(['me', '#ME', 'find', 'x', 'unknown', null])).toBe(TOPICS.length - 2)
    expect(countUnreadTopics(null)).toBe(TOPICS.length)
  })
})

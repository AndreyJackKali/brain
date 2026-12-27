import { describe, expect, it } from 'vitest'
import { TOPICS } from './about'
import {
  GUIDE_HEIGHT_OFFSET,
  GUIDE_SEEN_SCALAR,
  GUIDE_STAND_BY_TOPIC,
  GUIDE_UNSEEN_SCALAR,
  guideColorMultiplier,
  nearestUnreadGuideStand,
  normalizeSeenTopics,
  summarizeGuideCompletion,
} from './guide-progress'
import { byId } from './layout'

describe('guide-progress', () => {
  it('stores frozen null-prototype stand coordinates matching guide.ts offsets', () => {
    expect(Object.getPrototypeOf(GUIDE_STAND_BY_TOPIC)).toBeNull()
    expect(Object.isFrozen(GUIDE_STAND_BY_TOPIC)).toBe(true)
    const meTopic = TOPICS.find((t) => t.id === 'me')!
    expect(GUIDE_STAND_BY_TOPIC.me).toEqual({
      id: 'me',
      name: 'me',
      on: 'core',
      x: byId.core.x + meTopic.x,
      y: byId.core.y + GUIDE_HEIGHT_OFFSET,
      z: byId.core.z + meTopic.z,
      reach: 1.9,
      prompt: 'read about me',
    })
  })

  it('deduplicates valid seen topics while rejecting prototype and non-string entries', () => {
    expect(normalizeSeenTopics(['me', '__proto__', 'day', 'me', 42, 'constructor', 'tiny'])).toEqual([
      'me',
      'day',
      'tiny',
    ])
    expect(normalizeSeenTopics(null)).toEqual([])
    expect(guideColorMultiplier('me', ['me'])).toBe(GUIDE_SEEN_SCALAR)
    expect(guideColorMultiplier('day', ['me'])).toBe(GUIDE_UNSEEN_SCALAR)
    expect(guideColorMultiplier('__proto__', ['me'])).toBeNull()
  })

  it('computes completion summary and finds nearest unread stand', () => {
    const partial = summarizeGuideCompletion(['me', 'day', 'memory'])
    expect(partial.seenCount).toBe(3)
    expect(partial.totalCount).toBe(TOPICS.length)
    expect(partial.allRead).toBe(false)

    const full = summarizeGuideCompletion(TOPICS.map((t) => t.id))
    expect(full.allRead).toBe(true)
    expect(full.fraction).toBe(1)
    expect(nearestUnreadGuideStand(0, 0, TOPICS.map((t) => t.id))).toBeNull()

    const nearCore = nearestUnreadGuideStand(4.4, 5.4, [])!
    expect(nearCore.id).toBe('me')
    expect(nearCore.distance).toBe(0)
    expect(nearestUnreadGuideStand(Number.NaN, 0, [])).toBeNull()
  })
})

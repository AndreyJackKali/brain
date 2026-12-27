import { describe, expect, it } from 'vitest'
import { nextTopic, TOPICS, topicById, topicFor, type TopicId } from './about'

describe('about guards', () => {
  it('builds topicById without Object.prototype keys while preserving all topics', () => {
    expect(Object.getPrototypeOf(topicById)).toBeNull()
    for (const proto of ['constructor', 'toString', 'valueOf', '__proto__']) {
      expect((topicById as Record<string, unknown>)[proto]).toBeUndefined()
    }
    for (const t of TOPICS) {
      expect(topicById[t.id]).toBe(t)
    }
  })

  it('normalizes case, repeated hashes, whitespace, percent-encoding, and non-strings in topicFor()', () => {
    expect(topicFor('#TINY')).toBe('tiny')
    expect(topicFor('#Find')).toBe('x')
    expect(topicFor('##rules')).toBe('rules')
    expect(topicFor('  #Evolve  ')).toBe('evolve')
    expect(topicFor('#%6de')).toBe('me')
    expect(topicFor('#%ZZ')).toBeNull()
    expect(topicFor('###')).toBeNull()
    expect(topicFor(null as unknown as string)).toBeNull()
    expect(topicFor(undefined as unknown as string)).toBeNull()
  })

  it('wraps valid topics and falls back to TOPICS[0] for unknown IDs in nextTopic()', () => {
    expect(nextTopic(TOPICS.at(-1)!.id)).toBe(TOPICS[0])
    expect(nextTopic('unknown' as TopicId)).toBe(TOPICS[0])
  })
})

import { describe, expect, it } from 'vitest'
import { nextTopic, TOPICS, topicById, topicFor, type TopicId } from './about'

describe('about percent-encoded hash prefixes, alias navigation, and frozen topic catalog', () => {
  it('resolves percent-encoded leading # markers and rejects hash-only encoded fragments in topicFor', () => {
    expect(topicFor('#%23tiny')).toBe('tiny')
    expect(topicFor('%23find')).toBe('x')
    expect(topicFor('#%23%20evolve%20')).toBe('evolve')
    expect(topicFor('#%23%23')).toBeNull()
    expect(topicFor('%23')).toBeNull()
  })

  it('resolves legacy aliases, case-insensitive IDs, and non-strings safely in nextTopic', () => {
    const afterX = nextTopic('x')
    expect(nextTopic('find' as TopicId)).toBe(afterX)
    expect(nextTopic('X' as TopicId)).toBe(afterX)
    expect(nextTopic(null as unknown as TopicId)).toBe(TOPICS[0])
  })

  it('deep-freezes TOPICS, nested text/link arrays, and topicById against runtime mutation', () => {
    expect(Object.isFrozen(TOPICS)).toBe(true)
    expect(Object.isFrozen(TOPICS[0])).toBe(true)
    expect(Object.isFrozen(TOPICS[0].text)).toBe(true)
    expect(Object.isFrozen(TOPICS[0].links)).toBe(true)
    expect(Object.isFrozen(TOPICS[0].links[0])).toBe(true)
    expect(Object.isFrozen(topicById)).toBe(true)

    expect(() => {
      ;(topicById as Record<string, unknown>).injected = TOPICS[0]
    }).toThrow(TypeError)
    expect(() => {
      TOPICS[0].links.push({ label: 'evil', href: 'https://evil.example' })
    }).toThrow(TypeError)
  })
})

import { describe, expect, it } from 'vitest'
import { HANDS, SKILLS } from './skills'
import {
  lookupHandDescription,
  lookupInstalledByPath,
  lookupSkillDescription,
  summarizeInstalledCounts,
} from './skills-registry'

describe('world skills-registry selectors', () => {
  it('resolves hands and skills by canonical or brain/skills path and rejects prototype keys', () => {
    expect(lookupInstalledByPath('hands/slopcash')).toEqual({
      kind: 'hand',
      name: 'slopcash',
      path: 'hands/slopcash',
      description: HANDS.slopcash,
    })
    expect(lookupInstalledByPath('brain/skills/conversation')).toEqual({
      kind: 'skill',
      name: 'conversation',
      path: 'skills/conversation',
      description: SKILLS.conversation,
    })
    expect(lookupInstalledByPath('__proto__')).toBeUndefined()
    expect(lookupInstalledByPath('hands/slopcash\u200b')).toBeUndefined()
  })

  it('looks up individual hand and skill descriptions and tallies installed surfaces', () => {
    expect(lookupHandDescription('wallet')).toBe(HANDS.wallet)
    expect(lookupHandDescription('constructor')).toBeUndefined()
    expect(lookupSkillDescription('humor')).toBe(SKILLS.humor)
    expect(lookupSkillDescription('prototype')).toBeUndefined()

    const counts = summarizeInstalledCounts()
    expect(counts.hands).toBe(Object.keys(HANDS).length)
    expect(counts.skills).toBe(Object.keys(SKILLS).length)
    expect(counts.total).toBe(counts.hands + counts.skills)
  })
})

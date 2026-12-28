import { existsSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { HANDS, INSTALLED, SKILLS } from './skills'

const repoRoot = resolve(__dirname, '../../../..')

describe('world/skills canonical repository paths and runtime immutability', () => {
  it('emits real repository paths (hands/<name> and brain/skills/<name>) for every INSTALLED entry', () => {
    expect(INSTALLED.length).toBe(Object.keys(HANDS).length + Object.keys(SKILLS).length)
    for (const item of INSTALLED) {
      expect(item.path.startsWith('hands/') || item.path.startsWith('brain/skills/')).toBe(true)
      expect(existsSync(resolve(repoRoot, item.path))).toBe(true)
      expect(item.what.trim().length).toBeGreaterThan(0)
    }
  })

  it('deep-freezes HANDS, SKILLS, INSTALLED, and each entry object', () => {
    expect(Object.isFrozen(HANDS)).toBe(true)
    expect(Object.isFrozen(SKILLS)).toBe(true)
    expect(Object.isFrozen(INSTALLED)).toBe(true)
    for (const item of INSTALLED) {
      expect(Object.isFrozen(item)).toBe(true)
    }
  })
})

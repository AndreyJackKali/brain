import { HANDS, INSTALLED, SKILLS, type Hand } from './skills'

export type InstalledKind = 'hand' | 'skill'
export type SkillName = keyof typeof SKILLS

export interface InstalledSurface {
  readonly kind: InstalledKind
  readonly name: string
  readonly path: string
  readonly description: string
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

const BY_PATH: Readonly<Record<string, InstalledSurface>> = (() => {
  const table = Object.create(null) as Record<string, InstalledSurface>
  for (const [name, description] of Object.entries(HANDS)) {
    const path = `hands/${name}`
    table[path] = Object.freeze({ kind: 'hand', name, path, description })
  }
  for (const [name, description] of Object.entries(SKILLS)) {
    const path = `skills/${name}`
    table[path] = Object.freeze({ kind: 'skill', name, path, description })
  }
  return Object.freeze(table)
})()

export function lookupInstalledByPath(rawPath: unknown): InstalledSurface | undefined {
  if (typeof rawPath !== 'string' || hasUnsafeChar(rawPath)) return undefined
  const trimmed = rawPath.trim().replace(/^\/+|\/+$/g, '').toLowerCase()
  const normalized = trimmed.startsWith('brain/skills/') ? trimmed.slice('brain/'.length) : trimmed
  if (!normalized || FORBIDDEN_KEYS.has(normalized) || !Object.hasOwn(BY_PATH, normalized)) {
    return undefined
  }
  return BY_PATH[normalized]
}

export function lookupHandDescription(rawName: unknown): string | undefined {
  if (typeof rawName !== 'string' || hasUnsafeChar(rawName)) return undefined
  const name = rawName.trim().toLowerCase()
  if (!name || FORBIDDEN_KEYS.has(name)) return undefined
  const hit = BY_PATH[`hands/${name}`]
  return hit?.description
}

export function lookupSkillDescription(rawName: unknown): string | undefined {
  if (typeof rawName !== 'string' || hasUnsafeChar(rawName)) return undefined
  const name = rawName.trim().toLowerCase()
  if (!name || FORBIDDEN_KEYS.has(name)) return undefined
  const hit = BY_PATH[`skills/${name}`]
  return hit?.description
}

export function summarizeInstalledCounts(): Readonly<{ hands: number; skills: number; total: number }> {
  const hands = Object.keys(HANDS).length
  const skills = Object.keys(SKILLS).length
  return Object.freeze({
    hands,
    skills,
    total: INSTALLED.length,
  })
}

export type { Hand }

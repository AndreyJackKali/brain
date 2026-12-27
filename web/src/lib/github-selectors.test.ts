import { describe, expect, it } from 'vitest'
import {
  buildRawGitHubFileUrl,
  isTerminalMissingRead,
  normalizeGitHubContentPath,
  parseGitHubRepoSlug,
  unwrapRawReadText,
} from './github-selectors'

describe('lib github-selectors', () => {
  it('validates GitHub owner/name slugs and rejects .git suffixes, dots, and unsafe chars', () => {
    expect(parseGitHubRepoSlug('tiny-terminal/brain')).toEqual({
      owner: 'tiny-terminal',
      name: 'brain',
      slug: 'tiny-terminal/brain',
    })
    expect(parseGitHubRepoSlug('-bad/brain')).toBeNull()
    expect(parseGitHubRepoSlug('tiny-terminal/brain.git')).toBeNull()
    expect(parseGitHubRepoSlug('tiny-terminal/..')).toBeNull()
    expect(parseGitHubRepoSlug('tiny-terminal/brain\u200b')).toBeNull()
  })

  it('rejects multi-encoded traversal segments and builds clean raw.githubusercontent.com URLs', () => {
    expect(normalizeGitHubContentPath('brain/skills/hooks/SKILL.md')).toEqual([
      'brain',
      'skills',
      'hooks',
      'SKILL.md',
    ])
    expect(normalizeGitHubContentPath('brain/%2e%2e/secrets')).toBeNull()
    expect(normalizeGitHubContentPath('brain/%252e%252e/secrets')).toBeNull()

    expect(buildRawGitHubFileUrl('tiny-terminal/brain', '/docs/mind.md/')).toBe(
      'https://raw.githubusercontent.com/tiny-terminal/brain/main/docs/mind.md'
    )
    expect(buildRawGitHubFileUrl('tiny-terminal/brain', '../etc/passwd')).toBeNull()
  })

  it('unwraps RawRead ok payloads and distinguishes missing from unavailable', () => {
    expect(unwrapRawReadText({ status: 'ok', text: 'hello' })).toBe('hello')
    expect(unwrapRawReadText({ status: 'missing' })).toBeUndefined()
    expect(unwrapRawReadText({ status: 'unavailable' })).toBeUndefined()
    expect(isTerminalMissingRead({ status: 'missing' })).toBe(true)
    expect(isTerminalMissingRead({ status: 'unavailable' })).toBe(false)
  })
})

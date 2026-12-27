import { afterEach, describe, expect, it } from 'vitest'
import sitemap from './sitemap'

const origSite = process.env.NEXT_PUBLIC_SITE_URL

afterEach(() => {
  if (origSite === undefined) delete process.env.NEXT_PUBLIC_SITE_URL
  else process.env.NEXT_PUBLIC_SITE_URL = origSite
})

describe('sitemap URL guards', () => {
  it('rejects credentialed URLs and percent-encoded control characters by falling back to default origin', () => {
    for (const bad of [
      'https://user:secret@example.com/sub',
      'https://token@example.com/',
      'https://example.com/sub%00path',
      'https://example.com/sub%0apath',
      'https://example.com/sub%7fpath',
    ]) {
      process.env.NEXT_PUBLIC_SITE_URL = bad
      expect(sitemap().map((e) => e.url)).toEqual([
        'https://tinyterminal.wiki',
        'https://tinyterminal.wiki/glasgow/',
      ])
    }
  })

  it('collapses duplicate internal path slashes and evaluates NEXT_PUBLIC_SITE_URL dynamically', () => {
    process.env.NEXT_PUBLIC_SITE_URL = 'https://example.com//sub///nested//'
    expect(sitemap().map((e) => e.url)).toEqual([
      'https://example.com/sub/nested',
      'https://example.com/sub/nested/glasgow/',
    ])

    process.env.NEXT_PUBLIC_SITE_URL = 'https://mirror.example.org/'
    expect(sitemap().map((e) => e.url)).toEqual([
      'https://mirror.example.org',
      'https://mirror.example.org/glasgow/',
    ])
  })
})

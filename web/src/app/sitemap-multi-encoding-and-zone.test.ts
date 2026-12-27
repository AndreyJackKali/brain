import { afterEach, describe, expect, it } from 'vitest'
import sitemap, { resolveSiteUrl } from './sitemap'

const origSite = process.env.NEXT_PUBLIC_SITE_URL

afterEach(() => {
  if (origSite === undefined) delete process.env.NEXT_PUBLIC_SITE_URL
  else process.env.NEXT_PUBLIC_SITE_URL = origSite
})

describe('sitemap multi-encoding, zone-id, query/fragment, and format-control guards', () => {
  it('rejects backslashes, IPv6 zone IDs, query/hash components, format controls, lone surrogates, and multi-encoded traversal', () => {
    for (const bad of [
      'https://tinyterminal.wiki\\@evil.example',
      'https://[fe80::1%25eth0]/',
      'http://[::1%25lo]:3000',
      'https://example.com/sub?utm=1',
      'https://example.com/sub#section',
      'https://example.com/sub\u200bpath',
      'https://example.com/sub\u202epath',
      'https://example.com/sub\ud800path',
      'https://example.com/%2e%2e/escape',
      'https://example.com/%252e%252e/escape',
      'https://example.com/sub/%2fhidden',
      'https://example.com/sub/%255chidden',
      'https://example.com/sub/%2500null',
      'https://example.com/sub/%e2%80%8b',
    ]) {
      expect(resolveSiteUrl(bad), JSON.stringify(bad)).toBe('https://tinyterminal.wiki')
      process.env.NEXT_PUBLIC_SITE_URL = bad
      expect(sitemap().map((e) => e.url), JSON.stringify(bad)).toEqual([
        'https://tinyterminal.wiki',
        'https://tinyterminal.wiki/glasgow/',
      ])
    }
  })

  it('preserves clean subpaths while stripping trailing slashes', () => {
    expect(resolveSiteUrl('https://mirror.example.org/docs/v2/')).toBe('https://mirror.example.org/docs/v2')
  })
})

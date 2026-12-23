import { afterEach, describe, expect, it, vi } from 'vitest'

const origSite = process.env.NEXT_PUBLIC_SITE_URL

afterEach(() => {
  if (origSite === undefined) delete process.env.NEXT_PUBLIC_SITE_URL
  else process.env.NEXT_PUBLIC_SITE_URL = origSite
  vi.resetModules()
})

async function loadSitemap(site?: string) {
  if (site === undefined) delete process.env.NEXT_PUBLIC_SITE_URL
  else process.env.NEXT_PUBLIC_SITE_URL = site
  vi.resetModules()
  const mod = await import('./sitemap')
  return mod.default()
}

describe('sitemap', () => {
  it('strips trailing slashes, query strings, and fragments so /glasgow/ never has double slashes', async () => {
    const entries = await loadSitemap(' https://tinyterminal.wiki///?ref=1#top ')
    expect(entries.map((e) => e.url)).toEqual([
      'https://tinyterminal.wiki',
      'https://tinyterminal.wiki/glasgow/',
    ])

    const subpath = await loadSitemap('https://example.com/sub/')
    expect(subpath.map((e) => e.url)).toEqual([
      'https://example.com/sub',
      'https://example.com/sub/glasgow/',
    ])
  })

  it('falls back to the default origin when NEXT_PUBLIC_SITE_URL is empty, whitespace, malformed, or non-http(s)', async () => {
    for (const bad of ['', '   ', 'not a url', 'javascript:alert(1)', 'file:///etc/passwd']) {
      const entries = await loadSitemap(bad)
      expect(entries.map((e) => e.url)).toEqual([
        'https://tinyterminal.wiki',
        'https://tinyterminal.wiki/glasgow/',
      ])
    }
  })
})

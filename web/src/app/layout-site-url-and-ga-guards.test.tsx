import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('next/font/google', () => ({
  Chakra_Petch: () => ({ variable: 'chakra' }),
  Geist: () => ({ variable: 'geist' }),
  JetBrains_Mono: () => ({ variable: 'jetbrains' }),
}))
vi.mock('next/script', () => ({
  default: ({ id, src, children }: { id?: string; src?: string; children?: ReactNode }) => (
    <div data-script-id={id} data-script-src={src}>{children}</div>
  ),
}))
vi.mock('./globals.css', () => ({}))

const origGa = process.env.NEXT_PUBLIC_GA_ID
const origSite = process.env.NEXT_PUBLIC_SITE_URL

afterEach(() => {
  if (origGa === undefined) delete process.env.NEXT_PUBLIC_GA_ID
  else process.env.NEXT_PUBLIC_GA_ID = origGa
  if (origSite === undefined) delete process.env.NEXT_PUBLIC_SITE_URL
  else process.env.NEXT_PUBLIC_SITE_URL = origSite
  vi.resetModules()
})

async function loadLayout(env: { ga?: string; site?: string }) {
  if (env.ga === undefined) delete process.env.NEXT_PUBLIC_GA_ID
  else process.env.NEXT_PUBLIC_GA_ID = env.ga
  if (env.site === undefined) delete process.env.NEXT_PUBLIC_SITE_URL
  else process.env.NEXT_PUBLIC_SITE_URL = env.site
  vi.resetModules()
  return import('./layout')
}

describe('RootLayout NEXT_PUBLIC_SITE_URL and NEXT_PUBLIC_GA_ID hardening', () => {
  it('falls back to default metadataBase on credentialed, zoned, backslash, query/hash, control, or traversal URLs', async () => {
    for (const bad of [
      'https://user:secret@example.com/',
      'https://token@example.com/app',
      'https://[fe80::1%25eth0]/',
      'https://tinyterminal.wiki\\@evil.example',
      'https://example.com/app?x=1',
      'https://example.com/app#frag',
      'https://example.com/app\u202e',
      'https://example.com/app\u0085',
      'https://example.com/app/\ud800',
      'https://example.com/%2e%2e/secret',
      'https://example.com/%252e%252e/secret',
      'https://example.com/sub/%2500bad',
    ]) {
      const mod = await loadLayout({ site: bad })
      expect(String(mod.metadata.metadataBase), JSON.stringify(bad)).toBe('https://tinyterminal.wiki/')
    }

    const validSub = await loadLayout({ site: 'https://mirror.example.org//sub///nested//' })
    expect(String(validSub.metadata.metadataBase)).toBe('https://mirror.example.org/sub/nested/')
  })

  it('enforces bounded GA measurement ID lengths and canonicalizes lowercase prefixes/tags to uppercase', async () => {
    for (const badGa of ['G-1', 'AW-99', `G-${'A'.repeat(40)}`, 'G-ABC\u200b123']) {
      const { default: RootLayout } = await loadLayout({ ga: badGa })
      const html = renderToStaticMarkup(<RootLayout params={Promise.resolve({})}>body</RootLayout>)
      expect(html, badGa).not.toContain('googletagmanager.com')
    }

    const { default: RootLayout } = await loadLayout({ ga: ' g-abc123xyz ' })
    const html = renderToStaticMarkup(<RootLayout params={Promise.resolve({})}>body</RootLayout>)
    expect(html).toContain('data-script-src="https://www.googletagmanager.com/gtag/js?id=G-ABC123XYZ"')
    expect(html).toContain('gtag(&#x27;config&#x27;, &quot;G-ABC123XYZ&quot;);')
  })
})

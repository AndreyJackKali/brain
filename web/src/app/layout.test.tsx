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

describe('RootLayout env handling', () => {
  it('falls back to the default site URL instead of throwing on empty, malformed, or non-http NEXT_PUBLIC_SITE_URL', async () => {
    for (const bad of ['', '   ', 'not a url', 'javascript:alert(1)']) {
      const mod = await loadLayout({ site: bad })
      expect(String(mod.metadata.metadataBase)).toBe('https://tinyterminal.wiki/')
    }
    const custom = await loadLayout({ site: ' https://staging.example.com ' })
    expect(String(custom.metadata.metadataBase)).toBe('https://staging.example.com/')
  })

  it('omits analytics scripts for blank, whitespace, or invalid/injected NEXT_PUBLIC_GA_ID and emits valid IDs safely', async () => {
    for (const bad of ['', '   ', "G-123');alert(1);//", 'G-123&x=1']) {
      const { default: RootLayout } = await loadLayout({ ga: bad })
      const html = renderToStaticMarkup(<RootLayout params={Promise.resolve({})}>hi</RootLayout>)
      expect(html).not.toContain('googletagmanager.com')
      expect(html).not.toContain('alert(1)')
    }

    const { default: RootLayout } = await loadLayout({ ga: ' G-ABC123XYZ ' })
    const html = renderToStaticMarkup(<RootLayout params={Promise.resolve({})}>hi</RootLayout>)
    expect(html).toContain('data-script-src="https://www.googletagmanager.com/gtag/js?id=G-ABC123XYZ"')
    expect(html).toContain('gtag(&#x27;config&#x27;, &quot;G-ABC123XYZ&quot;);')
  })
})

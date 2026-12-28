import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'

describe('WorldPage static-export redirect metadata and link fallback', () => {
  it('declares canonical "/" and noindex/follow robots metadata so static /world/ export is not indexed as duplicate content', async () => {
    const mod = await import('./page')
    expect(mod.metadata).toBeDefined()
    expect(mod.metadata.alternates?.canonical).toBe('/')
    expect(mod.metadata.robots).toEqual({ index: false, follow: true })
  })

  it('invokes redirect("/") and renders a semantic root link fallback when redirect does not abort execution', async () => {
    const redirectSpy = vi.fn()
    vi.resetModules()
    vi.doMock('next/navigation', () => ({
      redirect: redirectSpy,
    }))
    try {
      const { default: WorldPage } = await import('./page')
      const html = renderToStaticMarkup(<WorldPage />)
      expect(redirectSpy).toHaveBeenCalledTimes(1)
      expect(redirectSpy).toHaveBeenCalledWith('/')
      expect(html).toContain('<main>')
      expect(html).toContain('href="/"')
      expect(html).toContain('Continue to tiny terminal')
    } finally {
      vi.doUnmock('next/navigation')
      vi.resetModules()
    }
  })
})

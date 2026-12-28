import { isValidElement } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { checkSnapshot, type HomeSnapshot } from '@/lib/snapshot'

describe('Home page build-time snapshot fallback and section recovery', () => {
  it('falls back to a checkSnapshot-valid unavailable snapshot when loadHomeSnapshot rejects', async () => {
    vi.resetModules()
    vi.doMock('@/lib/load-snapshot', () => ({
      loadHomeSnapshot: vi.fn(async () => {
        throw new Error('unexpected build-time loader failure')
      }),
    }))
    try {
      const { default: Home } = await import('./page')
      const element = await Home()
      expect(isValidElement<{ snapshot: HomeSnapshot }>(element)).toBe(true)
      if (!isValidElement<{ snapshot: HomeSnapshot }>(element)) return
      expect(checkSnapshot(element.props.snapshot)).toBeDefined()
      expect(element.props.snapshot.receipts.source).toBe('unavailable')
      expect(element.props.snapshot.stats.source).toBe('unavailable')
    } finally {
      vi.doUnmock('@/lib/load-snapshot')
      vi.resetModules()
    }
  })

  it('preserves a valid receipts section while recovering malformed generatedAt and stats sections', async () => {
    const validReceipts: HomeSnapshot['receipts'] = {
      source: 'live',
      url: 'https://github.com/tiny-terminal/diary/tree/main/receipts',
      head: 12,
      latest: [{ seq: 12, at: '2026-12-27T18:00:00Z', kind: 'x.post', url: 'https://x.com/tinyterminal_/status/1' }],
      tally: [{ kind: 'x.post', count: 1 }],
    }
    vi.resetModules()
    vi.doMock('@/lib/load-snapshot', () => ({
      loadHomeSnapshot: vi.fn(async () => ({
        generatedAt: 'not-an-iso-date',
        receipts: validReceipts,
        stats: { source: 'live', url: 'javascript:alert(1)' } as unknown as HomeSnapshot['stats'],
      })),
    }))
    try {
      const { default: Home } = await import('./page')
      const element = await Home()
      expect(isValidElement<{ snapshot: HomeSnapshot }>(element)).toBe(true)
      if (!isValidElement<{ snapshot: HomeSnapshot }>(element)) return
      expect(checkSnapshot(element.props.snapshot)).toBeDefined()
      expect(element.props.snapshot.receipts).toEqual(validReceipts)
      expect(element.props.snapshot.stats.source).toBe('unavailable')
    } finally {
      vi.doUnmock('@/lib/load-snapshot')
      vi.resetModules()
    }
  })
})

import { afterEach, describe, expect, it, vi } from 'vitest'
import { assemble, loadReceipts, parseReceipts, receiptUrl } from './receipts'

afterEach(() => vi.unstubAllGlobals())

describe('receipts repo traversal, timestamp, and days bounds guards', () => {
  it('blocks dot, traversal, .git, and trailing-hyphen owner names in GitHub receipt URLs', () => {
    for (const badRepo of ['owner/.', 'owner/..', 'owner/brain.git', 'owner/BRAIN.GIT', 'owner-/brain']) {
      expect(receiptUrl('github.create-repo', { repo: badRepo }), badRepo).toBeUndefined()
      expect(receiptUrl('github.open-pr', { repo: badRepo, number: 7 }), badRepo).toBeUndefined()
      expect(receiptUrl('github.push', { repo: badRepo, sha: 'abcdef1' }), badRepo).toBeUndefined()
    }
    expect(receiptUrl('github.create-repo', { repo: 'tiny-terminal/brain' })).toBe('https://github.com/tiny-terminal/brain')
  })

  it('rejects non-ISO or impossible calendar timestamps in parseReceipts', () => {
    expect(parseReceipts('{"seq":1,"at":"1","kind":"x.post","ref":{}}\n')).toEqual([])
    expect(parseReceipts('{"seq":1,"at":"2026-02-29T12:00:00Z","kind":"x.post","ref":{}}\n')).toEqual([])
    expect(parseReceipts('{"seq":1,"at":"2026-12-27T05:00:00Z","kind":"x.post","ref":{}}\n')).toHaveLength(1)
  })

  it('clamps negative or non-finite days in loadReceipts and negative head in assemble', async () => {
    expect(assemble(-5, [], 5).head).toBe(0)
    expect(assemble(Number.NaN, [], 5).head).toBe(0)

    const fetchMock = vi.fn(async (url: string | URL) => {
      const s = String(url)
      if (s.endsWith('/head.json')) return new Response('{"seq":9}', { status: 200 })
      if (s.includes('/git/trees/')) {
        return Response.json({
          tree: [
            { path: '2026/11/2026-11-12.jsonl' },
            { path: '2026/11/2026-11-11.jsonl' },
          ],
          truncated: false,
        })
      }
      return new Response('{"seq":9,"at":"2026-11-12T08:00:00Z","kind":"x.post","ref":{}}\n', { status: 200 })
    })
    vi.stubGlobal('fetch', fetchMock)

    for (const badDays of [-1, -3, 0, Number.NaN]) {
      const res = await loadReceipts({ days: badDays, latest: 5 })
      expect(res.source).toBe('live')
      expect(res.head).toBe(9)
      expect(res.latest).toEqual([])
    }
  })
})

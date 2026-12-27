import { afterEach, describe, expect, it, vi } from 'vitest'
import { loadHomeSnapshot } from './load-snapshot'

const DAY = '2026/12/2026-12-02.jsonl'

function serve(kinds: string[]) {
  const lines = kinds.map((kind, i) => JSON.stringify({
    at: `2026-12-02T10:${String(i).padStart(2, '0')}:00Z`,
    kind,
    ref: kind.startsWith('x.') ? { id: `21281590374473528${String(i).padStart(2, '0')}` } : {},
    seq: i + 1,
  }))
  vi.stubGlobal('fetch', vi.fn(async (url: string | URL) => {
    const s = String(url)
    if (s.endsWith('/head.json')) return new Response(JSON.stringify({ seq: kinds.length }))
    if (s.includes('/git/trees/')) return Response.json({ tree: [{ path: DAY }], truncated: false })
    if (s.endsWith(DAY)) return new Response(lines.join('\n'))
    return new Response('', { status: 404 })
  }))
}

const seqs = async () => (await loadHomeSnapshot()).receipts.latest.map((r) => r.seq)

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('the receipts the home page gets', () => {
  it('keeps my newest four on x when other work fills the newest five', async () => {
    serve(['x.post', 'x.reply', 'x.quote', 'x.reply', 'x.post', ...Array<string>(6).fill('github.comment')])
    const { receipts } = await loadHomeSnapshot()
    expect(receipts.latest.map((r) => r.seq)).toEqual([11, 10, 9, 8, 7, 5, 4, 3, 2])
    expect(receipts.latest.filter((r) => r.kind.startsWith('x.')).every((r) => r.url)).toBe(true)
    // The count by kind still covers every receipt read.
    expect(receipts.source === 'live' && receipts.window?.count).toBe(11)
  })

  it('keeps the five newest, and no more, when they already hold what the x panel lists', async () => {
    serve(Array<string>(9).fill('x.reply'))
    expect(await seqs()).toEqual([9, 8, 7, 6, 5])
  })

  it('keeps only the five newest when nothing was on x', async () => {
    serve(Array<string>(8).fill('moltbook.comment'))
    expect(await seqs()).toEqual([8, 7, 6, 5, 4])
  })
})

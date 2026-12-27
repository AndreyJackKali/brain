import { afterEach, describe, expect, it, vi } from 'vitest'
import { countingSince, isValidTotals, lastCall, loadLedger, zeroTokens, type Totals } from './ledger'

const savedApi = process.env.MIND_API_URL

afterEach(() => {
  vi.unstubAllGlobals()
  if (savedApi === undefined) delete process.env.MIND_API_URL
  else process.env.MIND_API_URL = savedApi
})

const BASE_TOTALS: Totals = {
  lanes: {
    mascot: { calls: 1, tokens: { input: 10, output: 6, reasoning: 2, cached: 4, total: 16 } },
    brain: { calls: 0, tokens: zeroTokens() },
  },
  sources: {
    reply: { calls: 1, tokens: { input: 10, output: 6, reasoning: 2, cached: 4, total: 16 } },
  },
}

describe('ledger strict ISO timestamps, token sub-count invariants, and optional Inference string fields', () => {
  it('rejects loose V8 Date.parse strings, impossible calendar dates, and sub-counts exceeding parent token counts', () => {
    for (const badTs of ['1', 'chrome 99', '2026-02-31T00:00:00Z', '2026-02-29T12:00:00Z']) {
      expect(
        isValidTotals({
          ...BASE_TOTALS,
          lanes: { ...BASE_TOTALS.lanes, mascot: { ...BASE_TOTALS.lanes.mascot, first: badTs } },
        }),
        badTs,
      ).toBe(false)

      const mixed: Totals = {
        lanes: {
          mascot: { calls: 1, tokens: zeroTokens(), first: badTs, last: badTs },
          brain: { calls: 1, tokens: zeroTokens(), first: '2026-12-27T08:00:00Z', last: '2026-12-27T08:00:00Z' },
        },
        sources: {},
      }
      expect(countingSince(mixed)).toBe('2026-12-27T08:00:00Z')
      expect(lastCall(mixed)).toBe('2026-12-27T08:00:00Z')
    }

    // cached > input or reasoning > output violates Tokens invariant
    expect(
      isValidTotals({
        ...BASE_TOTALS,
        lanes: {
          ...BASE_TOTALS.lanes,
          mascot: { calls: 1, tokens: { input: 5, output: 5, reasoning: 0, cached: 6, total: 10 } },
        },
      }),
    ).toBe(false)
    expect(
      isValidTotals({
        ...BASE_TOTALS,
        lanes: {
          ...BASE_TOTALS.lanes,
          mascot: { calls: 1, tokens: { input: 5, output: 5, reasoning: 6, cached: 0, total: 10 } },
        },
      }),
    ).toBe(false)
    expect(
      isValidTotals({
        ...BASE_TOTALS,
        sources: { '   ': { calls: 1, tokens: zeroTokens() } },
      }),
    ).toBe(false)
  })

  it('rejects non-string optional fields and non-ISO timestamps on Inference entries in loadLedger', async () => {
    process.env.MIND_API_URL = 'https://bot.example.com'
    const validEntry = {
      id: 'inf-1',
      at: '2026-12-27T08:00:00Z',
      lane: 'mascot',
      source: 'reply',
      model: 'smollm2',
      tokens: zeroTokens(),
    }

    for (const badPatch of [
      { at: '1' },
      { at: '2026-02-31T08:00:00Z' },
      { id: '   ' },
      { output: { nested: 'object' } },
      { reasoning: ['array'] },
      { kind: 123 },
      { responseId: false },
      { digest: 99 },
      { promptDigest: {} },
    ]) {
      vi.stubGlobal(
        'fetch',
        vi.fn(async () =>
          Response.json({
            generatedAt: '2026-12-27T08:00:00Z',
            totals: BASE_TOTALS,
            entries: [{ ...validEntry, ...badPatch }],
          }),
        ),
      )
      expect((await loadLedger()).source, JSON.stringify(badPatch)).toBe('unavailable')
    }
  })
})
